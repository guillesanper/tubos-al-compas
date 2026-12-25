"""La interfaz compilada, en un navegador y con el backend de verdad.

Antes hay que compilarla: npm --prefix frontend run build. Solo los diálogos del sistema
están simulados: cada uno devuelve lo siguiente que haya en `canciones` o en `destinos`.
"""

import base64
import os
import threading
import time
import wave
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pytest
from exportacion import analizar_video, medir_retraso
from pantalla import Pagina, abrir_navegador, cargar, conectar, servir_aplicacion
from tubos.api import puente as modulo_puente
from tubos.api.puente import Puente
from tubos.audio import transporte
from tubos.errores import ErrorTubos

FRECUENCIA = 48_000
TRANSPORTADA = "Transportada"
# Se queda con lo que sale por los altavoces y con el instante del reloj de cada bloque: si el
# equipo va cargado y se pierde uno, se sabe cuál.
GRABADORA = """
window.grabado = [];
const PROCESADOR = `registerProcessor("grabadora", class extends AudioWorkletProcessor {
  constructor() { super(); this.bloques = []; }
  process([entrada]) {
    if (entrada.length) this.bloques.push([currentFrame, entrada.map((canal) => canal.slice())]);
    if (this.bloques.length >= 16) this.port.postMessage(this.bloques.splice(0));
    return true;
  }
})`;
const conectar = AudioNode.prototype.connect;
AudioNode.prototype.connect = function (destino, ...resto) {
  if (destino instanceof AudioDestinationNode) conectar.call(this, this.context.grabadora);
  return conectar.call(this, destino, ...resto);
};
const Contexto = window.AudioContext;
window.AudioContext = class extends Contexto {
  // Con la frecuencia de los archivos, lo grabado se puede comparar con ellos exactamente.
  constructor() {
    super({ sampleRate: 48000 });
    this.grabadora = this.createGain();
    const modulo = URL.createObjectURL(new Blob([PROCESADOR], { type: "text/javascript" }));
    this.audioWorklet.addModule(modulo).then(() => {
      const nodo = new AudioWorkletNode(this, "grabadora", { numberOfOutputs: 0 });
      nodo.port.onmessage = ({ data }) => window.grabado.push(...data);
      conectar.call(this.grabadora, nodo);
    });
  }
};
"""
LEER_GRABADO = """(() => {
  const bloques = window.grabado;
  const muestras = new Float32Array(bloques.length * 256);
  bloques.forEach(([, [izquierdo, derecho]], i) => {
    muestras.set(izquierdo, i * 256);
    muestras.set(derecho ?? izquierdo, i * 256 + 128);
  });
  const bytes = new Uint8Array(muestras.buffer);
  let texto = "";
  for (let i = 0; i < bytes.length; i += 32768)
    texto += String.fromCharCode(...bytes.subarray(i, i + 32768));
  return [bloques.map(([instante]) => instante), btoa(texto)];
})()"""


@dataclass
class Aplicacion:
    pagina: Pagina
    direccion: str
    puente: Puente
    carpeta: Path
    temporales: Path
    canciones: list = field(default_factory=list)
    destinos: list = field(default_factory=list)
    propuestos: list = field(default_factory=list)

    def preguntar_destino(self, carpeta, nombre):
        self.propuestos.append(nombre)
        return self.destinos.pop(0)

    def crear_cancion(self, nombre="Canción de prueba.wav", segundos=20.0, semilla=1):
        """Ruido que cambia de volumen: cada instante es distinto de los demás."""
        azar = np.random.default_rng(semilla)
        t = np.arange(round(segundos * FRECUENCIA)) / FRECUENCIA
        volumen = 0.05 + 0.1 * np.abs(np.sin(2 * np.pi * 0.7 * t))
        onda = azar.normal(size=(len(t), 2)).clip(-3, 3) * volumen[:, None]
        ruta = self.carpeta / nombre
        with wave.open(str(ruta), "wb") as archivo:
            archivo.setnchannels(2)
            archivo.setsampwidth(2)
            archivo.setframerate(FRECUENCIA)
            archivo.writeframes(np.round(onda * 32767).astype("<i2").tobytes())
        return ruta

    def grabar(self):
        """Vuelve a abrir la página con la grabadora, que la seguridad de la página no deja."""
        self.pagina.pedir("Page.setBypassCSP", enabled=True)
        cargar(self.pagina, self.direccion, GRABADORA)

    def leer_grabado(self):
        """Todo lo que ha sonado, colocado según el reloj del audio."""
        instantes, texto = self.pagina.evaluar(LEER_GRABADO)
        if not instantes:
            return np.zeros((0, 2))
        bloques = np.frombuffer(base64.b64decode(texto), "<f4").reshape(-1, 2, 128)
        onda = np.zeros((instantes[-1] - instantes[0] + 128, 2))
        for instante, bloque in zip(instantes, bloques, strict=True):
            desde = instante - instantes[0]
            onda[desde : desde + 128] = bloque.T
        return onda

    def abrir(self, ruta=None):
        ruta = ruta or self.crear_cancion()
        self.canciones.append(ruta)
        self.pagina.pulsar("Elegir otra canción…" if self.hay_cancion() else "Elegir canción…")
        self.pagina.esperar_texto(ruta.stem)
        self.pagina.esperar("!document.querySelector('progress')")

    def hay_cancion(self):
        return "Elegir otra canción…" in self.pagina.texto()

    def transportar(self, semitonos=2, calidad="Rápida"):
        self.pagina.fijar_tono(semitonos)
        self.pagina.pulsar(calidad)
        self.pagina.pulsar("Transportar")
        self.pagina.esperar("!document.querySelector('progress')", 60)

    def guardados(self):
        """Los archivos del almacén, del más antiguo al más nuevo."""
        return [g.ruta for g in self.puente._almacen._guardados.values()]


@pytest.fixture(scope="module")
def puerto():
    with abrir_navegador() as puerto:
        yield puerto


@pytest.fixture
def aplicacion(puerto, tmp_path):
    carpeta = tmp_path / "Mi música"
    carpeta.mkdir()
    with conectar(puerto) as pagina:
        app = Aplicacion(pagina, "", None, carpeta, tmp_path / "temporales")
        with servir_aplicacion(
            app.temporales, lambda _: app.canciones.pop(0), app.preguntar_destino
        ) as (direccion, puente):
            app.direccion, app.puente = direccion, puente
            cargar(pagina, direccion)
            yield app
            pagina.pedir("Page.navigate", url="about:blank")
        assert pagina.errores == []


def _leer(ruta):
    with wave.open(str(ruta), "rb") as archivo:
        datos = archivo.readframes(archivo.getnframes())
    return np.frombuffer(datos, "<i2").reshape(-1, 2) / 2**15


def _buscar(trozo, onda):
    """En qué muestra de la onda está el trozo, y cuánto se parecen, de 0 a 1."""
    puntos = 1 << (len(trozo) + len(onda)).bit_length()
    producto = np.fft.rfft(onda, puntos) * np.conj(np.fft.rfft(trozo, puntos))
    parecido = np.fft.irfft(producto, puntos)[: len(onda) - len(trozo)]
    sitio = int(np.argmax(parecido))
    fuerza = np.linalg.norm(trozo) * np.linalg.norm(onda[sitio : sitio + len(trozo)])
    return sitio, parecido[sitio] / max(fuerza, 1e-9)


def test_al_comparar_no_salta_la_posicion(aplicacion):
    app, pagina = aplicacion, aplicacion.pagina
    app.grabar()
    app.abrir()
    app.transportar()
    original, transportada = (_leer(ruta) for ruta in app.guardados())
    pagina.pulsar("Reproducir")
    for version in ("Original", TRANSPORTADA) * 4:
        time.sleep(0.6)
        pagina.pulsar(version)
    time.sleep(0.6)
    pagina.pulsar("Detener")
    grabado = app.leer_grabado()
    sonido = np.flatnonzero(np.abs(grabado[:, 0]) > 1e-4)
    grabado = grabado[sonido[0] : sonido[-1]]
    ancho = FRECUENCIA // 20
    origenes, versiones = [], []
    for inicio in range(0, len(grabado) - ancho, ancho):
        trozo = grabado[inicio : inicio + ancho, 0]
        lugares = [_buscar(trozo, onda[:, 0]) for onda in (original, transportada)]
        mejor = max((0, 1), key=lambda i: lugares[i][1])
        sitio, parecido = lugares[mejor]
        if parecido > 0.95:
            origenes.append(sitio - inicio)
            versiones.append(mejor)
    cambios = int(np.sum(np.diff(versiones) != 0))
    salto = max(origenes) - min(origenes)
    print(f"{cambios} cambios de versión, salto máximo de {salto} muestras")
    assert cambios == 8
    assert salto <= 1


def test_lo_que_se_guarda_es_lo_que_se_oye(aplicacion):
    app, pagina = aplicacion, aplicacion.pagina
    app.grabar()
    app.abrir()
    antes = (app.carpeta / "Canción de prueba.wav").read_bytes()
    app.transportar(-3, "Fina, conservando el timbre")
    destino = app.carpeta / "Elegida por mí.wav"
    app.destinos.append(destino)
    pagina.pulsar("Guardar el audio transportado…")
    pagina.esperar_texto("Audio guardado")
    assert str(destino) in pagina.texto()
    assert app.propuestos == ["Canción de prueba (-3).wav"]
    assert destino.read_bytes() == app.guardados()[-1].read_bytes()
    # Y suena eso mismo, sin tocar el volumen ni los canales.
    pagina.pulsar("Reproducir")
    time.sleep(1)
    pagina.pulsar("Detener")
    grabado = app.leer_grabado()
    desde = np.flatnonzero(np.abs(grabado[:, 0]) > 1e-4)[0] + FRECUENCIA // 10
    trozo = grabado[desde : desde + FRECUENCIA // 2]
    guardado = _leer(destino)
    sitio, _ = _buscar(trozo[:, 0], guardado[:, 0])
    assert np.abs(trozo - guardado[sitio : sitio + len(trozo)]).max() < 1e-4
    pagina.pulsar("Restaurar el original")
    assert "Guardar el audio" not in pagina.texto()
    assert "0 semitonos" in pagina.texto()
    assert (app.carpeta / "Canción de prueba.wav").read_bytes() == antes


def test_cerrar_los_dialogos_sin_elegir_no_cambia_nada(aplicacion):
    app, pagina = aplicacion, aplicacion.pagina
    app.canciones.append(None)
    pagina.pulsar("Elegir canción…")
    pagina.esperar("true")
    pagina.esperar("!document.querySelector('.aviso')")
    app.abrir()
    app.transportar()
    app.canciones.append(None)
    pagina.pulsar("Elegir otra canción…")
    assert pagina.esperar("document.body.innerText.includes('Transportada (+2')")
    app.destinos.append(None)
    pagina.pulsar("Guardar el audio transportado…")
    pagina.esperar("true")
    assert app.propuestos and not app.canciones and not app.destinos
    pagina.esperar(f"({_ACTIVO})('Guardar el audio transportado…')")
    assert "guardado" not in pagina.texto().lower()
    assert not pagina.evaluar("document.querySelector('.aviso')?.innerText ?? ''")


_ACTIVO = """(texto) => [...document.querySelectorAll('button')]
  .some((boton) => boton.textContent === texto && !boton.disabled)"""


def _fallar_programa(*_):
    raise ErrorTubos("programa_no_encontrado", "No está el programa.", "Vuelve a instalar.")


def test_cada_error_se_ve_y_se_puede_seguir(aplicacion, monkeypatch):
    app, pagina = aplicacion, aplicacion.pagina
    mala = app.carpeta / "mala.mp3"
    mala.write_bytes(b"no es musica" * 1000)
    app.canciones.append(mala)
    pagina.pulsar("Elegir canción…")
    pagina.esperar_texto("«mala.mp3» no es una canción")
    app.abrir()
    assert "mala.mp3" not in pagina.texto()

    with monkeypatch.context() as cambios:
        cambios.setattr(transporte, "buscar_programa", _fallar_programa)
        app.transportar(2)
        assert "No está el programa." in pagina.texto()
    app.transportar(2)
    assert "No está el programa." not in pagina.texto()

    # Otra canción que falla no quita la que hay ni su resultado.
    app.canciones.append(mala)
    pagina.pulsar("Elegir otra canción…")
    pagina.esperar_texto("«mala.mp3» no es una canción")
    assert "Canción de prueba" in pagina.texto()
    assert "Transportada (+2" in pagina.texto()

    destino = app.carpeta / "anterior.wav"
    destino.write_bytes(b"lo que habia")
    with monkeypatch.context() as cambios:
        # Se corta a medio escribir, como con el disco lleno.
        def abrir(ruta, *opciones, original=Path.open):
            archivo = original(ruta, *opciones)
            if ruta.suffix == ".parcial":
                archivo.write(b"a medias")
                archivo.write = _sin_espacio
            return archivo

        def _sin_espacio(_):
            raise OSError(28, "No queda espacio")

        cambios.setattr(Path, "open", abrir)
        app.destinos.append(destino)
        pagina.pulsar("Guardar el audio transportado…")
        pagina.esperar_texto("No se ha podido guardar el audio.")
    assert destino.read_bytes() == b"lo que habia"
    assert sorted(ruta.name for ruta in app.carpeta.iterdir()) == [
        "Canción de prueba.wav",
        "anterior.wav",
        "mala.mp3",
    ]
    app.destinos.append(destino)
    pagina.pulsar("Guardar el audio transportado…")
    pagina.esperar_texto("Audio guardado")
    assert "No se ha podido guardar" not in pagina.texto()
    assert destino.read_bytes() == app.guardados()[-1].read_bytes()


def _frenar(monkeypatch, lugar, nombre):
    """Hace esperar a esa función del backend hasta que se cancele. Avisa al entrar."""
    original = getattr(lugar, nombre)

    def lenta(contexto, *argumentos, **opciones):
        contexto.avanzar(0.3, "Frenada")
        fin = time.monotonic() + 20
        while time.monotonic() < fin:
            contexto.comprobar_cancelacion()
            time.sleep(0.01)
        return original(contexto, *argumentos, **opciones)

    monkeypatch.setattr(lugar, nombre, lenta)


def test_cancelar_en_cada_paso(aplicacion, monkeypatch):
    app, pagina = aplicacion, aplicacion.pagina
    with monkeypatch.context() as cambios:
        _frenar(cambios, modulo_puente, "importar_audio")
        app.canciones.append(app.crear_cancion())
        pagina.pulsar("Elegir canción…")
        pagina.pulsar("Cancelar", veces=3)
        pagina.esperar_texto("Importación cancelada.")
    app.abrir()
    assert "Importación cancelada" not in pagina.texto()
    with monkeypatch.context() as cambios:
        _frenar(cambios, modulo_puente, "transportar_audio")
        pagina.fijar_tono(2)
        pagina.pulsar("Transportar")
        pagina.pulsar("Cancelar", veces=3)
        pagina.esperar_texto("Transporte cancelado.")
    app.transportar(2)
    assert "Transporte cancelado" not in pagina.texto()
    destino = app.carpeta / "anterior.wav"
    destino.write_bytes(b"lo que habia")
    with monkeypatch.context() as cambios:
        _frenar(cambios, modulo_puente, "guardar_audio")
        app.destinos.append(destino)
        pagina.pulsar("Guardar el audio transportado…")
        pagina.pulsar("Cancelar", veces=3)
        pagina.esperar_texto("Guardado cancelado.")
    assert destino.read_bytes() == b"lo que habia"
    assert len(app.guardados()) == 2


def test_al_abrir_el_resultado_no_se_ofrece_cancelar(aplicacion):
    """Con una canción larga tarda, y ya no hay nada que cancelar."""
    app, pagina = aplicacion, aplicacion.pagina
    app.abrir()
    pagina.evaluar("""(() => {
      const leer = AudioContext.prototype.decodeAudioData;
      AudioContext.prototype.decodeAudioData = async function (...datos) {
        await new Promise((seguir) => (window.seguir = seguir));
        return leer.apply(this, datos);
      };
    })()""")
    pagina.fijar_tono(2)
    pagina.pulsar("Rápida")
    pagina.pulsar("Transportar")
    pagina.esperar_texto("Abriendo el resultado")
    assert not pagina.esta("Cancelar")
    pagina.evaluar("window.seguir()")
    pagina.esperar_texto("Transportada (+2")


def test_pulsar_muchas_veces_no_repite_nada(aplicacion):
    app, pagina = aplicacion, aplicacion.pagina
    app.canciones += [app.crear_cancion()] * 5
    pagina.pulsar("Elegir canción…", veces=5)
    pagina.esperar_texto("Reproducir")
    pagina.esperar("!document.querySelector('progress')")
    assert len(app.canciones) == 4
    pagina.fijar_tono(4)
    pagina.pulsar("Rápida")
    pagina.pulsar("Transportar", veces=5)
    pagina.esperar_texto("Transportada (+4")
    assert len(app.guardados()) == 2
    app.destinos += [app.carpeta / f"{i}.wav" for i in range(5)]
    pagina.pulsar("Guardar el audio transportado…", veces=5)
    pagina.esperar_texto("Audio guardado")
    # Al terminar se puede volver a guardar, pero no mientras se guarda.
    assert 1 <= len(app.propuestos) <= 5
    for _ in range(6):
        pagina.pulsar("Original")
        pagina.pulsar(TRANSPORTADA)
    pagina.pulsar("Reproducir", veces=2)
    pagina.pulsar("Detener", veces=3)
    assert pagina.esta("Reproducir")


def test_cambiar_de_cancion_mientras_suena_la_transportada(aplicacion):
    app, pagina = aplicacion, aplicacion.pagina
    app.grabar()
    app.abrir()
    app.transportar(5)
    pagina.pulsar("Reproducir")
    app.abrir(app.crear_cancion("Otra.wav", segundos=8, semilla=2))
    texto = pagina.texto()
    assert "Canción de prueba" not in texto
    assert "Otra (0:08)" in texto
    assert "Transportada" not in texto
    assert "0 semitonos" in texto
    assert "0:00 / 0:08" in texto
    assert pagina.esta("Reproducir")
    # Lo que sonaba se ha callado.
    time.sleep(0.3)
    pagina.evaluar("window.grabado.length = 0")
    time.sleep(0.4)
    assert not app.leer_grabado().any()


def test_transportar_mientras_suena_y_llegar_al_final(aplicacion):
    app, pagina = aplicacion, aplicacion.pagina
    app.abrir(app.crear_cancion("Corta.wav", segundos=6))
    pagina.pulsar("Reproducir")
    app.transportar(2)
    assert pagina.esta("Pausar")
    pagina.esperar_texto("0:03 /")
    pagina.esperar(f"({_ACTIVO})('Reproducir')", 10)
    assert "0:00 / 0:06" in pagina.texto()


def test_se_guarda_lo_pedido_aunque_se_abra_otra_cancion(aplicacion, monkeypatch):
    app, pagina = aplicacion, aplicacion.pagina
    app.abrir()
    app.transportar(5)
    esperado = app.guardados()[-1].read_bytes()
    seguir = threading.Event()
    original = modulo_puente.guardar_audio

    def esperar(*argumentos):
        assert seguir.wait(20)
        return original(*argumentos)

    monkeypatch.setattr(modulo_puente, "guardar_audio", esperar)
    app.destinos.append(app.carpeta / "de la primera.wav")
    pagina.pulsar("Guardar el audio transportado…")
    pagina.esperar("!!document.querySelector('progress')")
    app.canciones.append(app.crear_cancion("Otra.wav", segundos=8, semilla=2))
    pagina.pulsar("Elegir otra canción…")
    pagina.esperar_texto("Otra (0:08)")
    app.transportar(3)
    seguir.set()
    pagina.esperar(f"({_ACTIVO})('Guardar el audio transportado…')")
    assert (app.carpeta / "de la primera.wav").read_bytes() == esperado


def test_todo_se_puede_hacer_con_el_teclado(aplicacion):
    app, pagina = aplicacion, aplicacion.pagina
    app.canciones.append(app.crear_cancion())
    pagina.enfocar("Elegir canción…")
    pagina.teclear("Enter")
    pagina.esperar_texto("Reproducir")
    pagina.enfocar("Tono")
    pagina.teclear("ArrowUp", 3)
    pagina.teclear("ArrowLeft")
    assert "+2 semitonos" in pagina.texto()
    # A un grupo de opciones se entra una vez, y se elige con las flechas.
    pagina.teclear("Tab")
    pagina.teclear("ArrowDown", 2)
    pagina.enfocar("Transportar")
    pagina.teclear("Enter")
    pagina.esperar_texto("Transportada (+2")
    assert app.puente._almacen._transportes.popitem()[0].variante == "r2"
    pagina.enfocar(TRANSPORTADA)
    pagina.teclear("ArrowUp")
    assert pagina.evaluar("document.querySelector('[name=version]').checked")
    pagina.enfocar("Reproducir")
    pagina.teclear(" ")
    pagina.enfocar("Pausar")
    pagina.teclear(" ")
    app.destinos.append(app.carpeta / "teclado.wav")
    pagina.enfocar("Guardar el audio transportado…")
    pagina.teclear("Enter")
    pagina.esperar_texto("Audio guardado")
    # El botón se quita mientras se guarda, pero el foco no vuelve al principio de la página.
    pagina.teclear("Tab")
    assert pagina.evaluar("document.activeElement.textContent") in (
        "Guardar el audio transportado…",
        "Comprobar programas",
    )
    # Y se ve dónde está.
    assert pagina.evaluar("getComputedStyle(document.activeElement).outlineStyle") == "solid"


@pytest.mark.parametrize(("ancho", "alto"), [(960, 640), (1280, 640)])
def test_cabe_en_una_ventana_pequena(aplicacion, ancho, alto):
    """960 × 640 es la menor que admite."""
    app, pagina = aplicacion, aplicacion.pagina
    pagina.pedir(
        "Emulation.setDeviceMetricsOverride",
        width=ancho,
        height=alto,
        deviceScaleFactor=1,
        mobile=False,
    )
    try:
        app.abrir(app.crear_cancion("Una_canción_con_un_nombre_" + "muy_largo_" * 12 + ".wav"))
        app.transportar(-12)
        app.destinos.append(app.carpeta / ("Sin_espacios_" * 12 + ".wav"))
        pagina.pulsar("Guardar el audio transportado…")
        pagina.esperar_texto("Audio guardado")
        pagina.pulsar("Abrir la demostración")
        pagina.esperar_texto("Exportar vídeo…")
        fuera = pagina.evaluar("""[...document.querySelectorAll("main *")]
          .filter((e) => e.getBoundingClientRect().right > innerWidth + 1
            || e.scrollWidth > e.clientWidth + 1 && getComputedStyle(e).display !== "inline"
              && !["CANVAS", "INPUT", "PROGRESS", "OUTPUT"].includes(e.tagName))
          .map((e) => `${e.tagName}.${e.className}: ${e.textContent.slice(0, 40)}`)""")
        if captura := os.environ.get("TUBOS_CAPTURAS"):
            imagen = pagina.pedir("Page.captureScreenshot", captureBeyondViewport=True)["data"]
            Path(captura, f"{ancho}.png").write_bytes(base64.b64decode(imagen))
        assert fuera == []
    finally:
        pagina.pedir("Emulation.clearDeviceMetricsOverride")


def test_el_fondo_se_elige_y_se_ve(aplicacion):
    pagina = aplicacion.pagina
    pagina.pulsar("Abrir la demostración")
    pagina.esperar("document.querySelector('canvas')?.width > 300")
    # Un punto de la esquina, donde solo hay fondo.
    esquina = "document.querySelector('canvas').getContext('2d').getImageData(3, 3, 1, 1).data[0]"
    pagina.esperar(f"{esquina} > 0 && {esquina} < 60")
    pagina.pulsar("Blanco")
    pagina.esperar(f"{esquina} > 240")
    pagina.pulsar("Oscuro")
    pagina.esperar(f"{esquina} < 60")


def test_la_demostracion_se_oye_y_se_exporta(aplicacion):
    app, pagina = aplicacion, aplicacion.pagina
    app.abrir()
    app.transportar()
    pagina.pulsar("Reproducir")
    pagina.pulsar("Abrir la demostración", veces=3)
    pagina.esperar_texto("Exportar vídeo…")
    audio = app.puente._medios.buscar(pagina.evaluar(DIRECCION_DEMOSTRACION))
    # Solo suena un reproductor: al empezar la demostración se pausa la canción.
    assert pagina.esta("Pausar")
    pagina.pulsar("Reproducir", dentro=".reproductor")
    pagina.esperar("document.querySelectorAll('.controles button').length === 4")
    pausas = "[...document.querySelectorAll('button')].filter((b) => b.textContent === 'Pausar')"
    assert pagina.evaluar(f"{pausas}.length") == 1
    pagina.pulsar("Detener", dentro=".reproductor")

    pagina.pulsar("720p")
    pagina.pulsar("30")
    app.destinos.append(None)
    pagina.pulsar("Exportar vídeo…")
    pagina.esperar(f"({_ACTIVO})('Exportar vídeo…')")
    destino = app.carpeta / "Mi vídeo.mp4"
    destino.write_bytes(b"lo que habia")
    app.destinos.append(destino)
    pagina.pulsar("Exportar vídeo…")
    pagina.esperar_texto("de 1")
    pagina.pulsar("Cancelar", veces=2)
    pagina.esperar_texto("Exportación cancelada.")
    assert destino.read_bytes() == b"lo que habia"
    app.destinos.append(destino)
    pagina.pulsar("Exportar vídeo…")
    pagina.esperar_texto("Vídeo guardado", 180)
    analisis = analizar_video(destino)
    assert analisis["pistas"] == ["video", "audio"]
    assert (analisis["alto"], analisis["fps"]) == (720, 30)
    retraso, _ = medir_retraso(destino, audio)
    assert retraso == pytest.approx(2, abs=0.001)
    assert [ruta.name for ruta in app.temporales.rglob("*.mp4")] == []


DIRECCION_DEMOSTRACION = """performance.getEntriesByType("resource")
  .map(({ name }) => name).filter((name) => name.includes("/medios/")).at(-1)"""
