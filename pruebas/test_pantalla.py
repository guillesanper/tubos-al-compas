"""La interfaz compilada, en un navegador y con el backend de verdad.

Antes hay que compilarla: npm --prefix frontend run build. Solo los diálogos del sistema
están simulados: cada uno devuelve lo siguiente que haya en `canciones` o en `destinos`.
"""

import base64
import io
import os
import subprocess
import threading
import time
import wave
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pytest
from canciones_con_ritmo import crear
from exportacion import analizar_video, decodificar, leer_fotograma, medir_retraso
from gestos import (
    arrastrar,
    escribir_tempo,
    esperar_piano_roll,
    pulsar_nota,
    punto_del_piano_roll,
    situar,
)
from imagenes_de_prueba import crear_imagen
from mido import Message, MetaMessage, MidiFile, MidiTrack
from pantalla import (
    CONTROL,
    MAYUSCULAS,
    Pagina,
    abrir_navegador,
    cargar,
    conectar,
    servir_aplicacion,
)
from PIL import Image
from principio_a_fin import FONDO_MINIMO, MELODIA, VECES, crear_proyecto, exportar_proyecto
from tubos.api import puente as modulo_puente
from tubos.api.puente import Puente
from tubos.audio import transporte
from tubos.audio.deteccion import detectar_ritmo
from tubos.audio.sintesis import TUBO, Sonido, sintetizar
from tubos.contratos import Deteccion
from tubos.errores import ErrorTubos
from tubos.imagen import almacen
from tubos.musica.tempo import TICKS_POR_NEGRA, CambioTempo, MapaTempo
from tubos.rutas import buscar_programa
from verificar_sincronia import describir, verificar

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
    window.contexto = this;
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


_SIN_DIALOGO = "!document.querySelector('dialog[open]')"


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
    proyectos: list = field(default_factory=list)
    midis: list = field(default_factory=list)
    imagenes: list = field(default_factory=list)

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
        # A veces Chromium da el mismo instante a varios bloques seguidos y luego salta lo que
        # faltaba. No se ha perdido ninguno: cada uno va detrás del anterior.
        for i in range(1, len(instantes)):
            instantes[i] = max(instantes[i], instantes[i - 1] + 128)
        onda = np.zeros((instantes[-1] - instantes[0] + 128, 2))
        for instante, bloque in zip(instantes, bloques, strict=True):
            desde = instante - instantes[0]
            onda[desde : desde + 128] = bloque.T
        return onda

    def abrir(self, ruta=None):
        """Crea un proyecto con una canción y pierde lo que hubiera sin guardar."""
        ruta = ruta or self.crear_cancion()
        self.pedir_proyecto(ruta)
        self.pagina.esperar(_SIN_DIALOGO)
        self.pagina.esperar_texto(ruta.stem)
        self.pagina.esperar("!document.querySelector('progress')")

    def pedir_proyecto(self, ruta):
        """Rellena el formulario y lo envía, sin esperar a que salga bien."""
        self.pagina.pulsar("Nuevo proyecto…")
        self.no_guardar()
        self.elegir_cancion(ruta)
        self.pagina.pulsar("Crear proyecto")

    def elegir_cancion(self, ruta):
        self.canciones.append(ruta)
        self.pagina.pulsar("Elegir canción…")
        self.esperar_dialogos()
        self.pagina.esperar_texto(ruta.name)

    def no_guardar(self):
        """Si pregunta por los cambios, los pierde."""
        if self.pagina.esta("No guardar"):
            self.pagina.pulsar("No guardar")

    def transportar(self, semitonos=2, calidad="Rápida"):
        self.pagina.fijar_tono(semitonos)
        self.pagina.pulsar(calidad)
        self.pagina.pulsar("Transportar")
        self.pagina.esperar("!document.querySelector('progress')", 60)

    def reproducir(self):
        """Empieza y espera a que suene: antes del segundo 0 solo caen los bloques."""
        self.pagina.pulsar("Reproducir")
        # Antes del segundo 0 el tiempo lleva un menos: «−0:01».
        self.pagina.esperar("/[^−]0:01 \\//.test(document.body.innerText)")

    def esperar_dialogos(self):
        """Hasta que se haya respondido a todos los que se han abierto."""
        fin = time.monotonic() + 30
        while self.canciones or self.destinos:
            assert time.monotonic() < fin, "Falta por abrirse un diálogo"
            time.sleep(0.02)

    def guardados(self):
        """Los archivos del almacén, del más antiguo al más nuevo."""
        return [g.ruta for g in self.puente._almacen._guardados.values()]


@pytest.fixture(scope="module")
def puerto():
    with abrir_navegador() as puerto:
        yield puerto


@pytest.fixture
def aplicacion(puerto, tmp_path, monkeypatch):
    # Casi todas las pruebas marcan el ritmo. Las que lo buscan de verdad lo dicen.
    monkeypatch.setattr(modulo_puente, "detectar_ritmo", lambda *_: (None, Deteccion.SIN_PULSO))
    carpeta = tmp_path / "Mi música"
    carpeta.mkdir()
    with conectar(puerto) as pagina:
        app = Aplicacion(pagina, "", None, carpeta, tmp_path / "temporales")
        with servir_aplicacion(
            app.temporales,
            lambda _: app.canciones.pop(0),
            app.preguntar_destino,
            lambda _: app.proyectos.pop(0),
            preguntar_midi=lambda _: app.midis.pop(0),
            preguntar_imagen=lambda _: app.imagenes.pop(0),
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
    app.reproducir()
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
    app.reproducir()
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
    pagina.pulsar("Nuevo proyecto…")
    pagina.pulsar("Elegir canción…")
    app.esperar_dialogos()
    pagina.esperar(f"({_ACTIVO})('Elegir canción…')")
    assert not pagina.esta("Crear proyecto")
    assert not pagina.evaluar("document.querySelector('.aviso')?.innerText ?? ''")
    pagina.pulsar("Cancelar", dentro="dialog")
    pagina.esperar(_SIN_DIALOGO)
    app.abrir()
    app.transportar()
    # Cerrar el formulario tampoco, ni aunque ya se haya elegido la canción.
    pagina.pulsar("Nuevo proyecto…")
    app.no_guardar()
    app.elegir_cancion(app.crear_cancion("Otra.wav", segundos=8))
    pagina.teclear("Escape")
    pagina.esperar(_SIN_DIALOGO)
    assert "Otra" not in pagina.texto()
    assert "Transportada (+2" in pagina.texto()
    app.destinos.append(None)
    pagina.pulsar("Guardar el audio transportado…")
    app.esperar_dialogos()
    assert app.propuestos == ["Canción de prueba (+2).wav"]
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
    app.pedir_proyecto(mala)
    pagina.esperar_texto("«mala.mp3» no es una canción")
    _capturar_si_se_pide(pagina, "nuevo-con-error.png")
    # El formulario sigue ahí, para elegir otra.
    app.canciones.append(app.crear_cancion())
    pagina.pulsar("Cambiar canción…")
    pagina.esperar_texto("Canción de prueba.wav")
    assert "no es una canción" not in pagina.texto()
    pagina.pulsar("Crear proyecto")
    pagina.esperar(_SIN_DIALOGO)
    assert "mala.mp3" not in pagina.texto()

    with monkeypatch.context() as cambios:
        cambios.setattr(transporte, "buscar_programa", _fallar_programa)
        app.transportar(2)
        assert "No está el programa." in pagina.texto()
    app.transportar(2)
    assert "No está el programa." not in pagina.texto()

    # Otra canción que falla no quita la que hay ni su resultado.
    app.pedir_proyecto(mala)
    pagina.esperar_texto("«mala.mp3» no es una canción")
    pagina.pulsar("Cancelar", dentro="dialog")
    pagina.esperar(_SIN_DIALOGO)
    assert "mala.mp3" not in pagina.texto()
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
        app.pedir_proyecto(app.crear_cancion())
        pagina.esperar("!!document.querySelector('dialog progress')")
        _capturar_si_se_pide(pagina, "nuevo-preparando.png")
        # Con Escape se cancela, pero no se pierde lo escrito.
        pagina.teclear("Escape")
        pagina.esperar_texto("Importación cancelada.")
        assert pagina.esta("Crear proyecto")
        pagina.pulsar("Crear proyecto")
        pagina.esperar("!!document.querySelector('dialog progress')")
        pagina.pulsar("Cancelar", dentro="dialog")
        pagina.esperar_texto("Importación cancelada.")
    pagina.pulsar("Crear proyecto")
    pagina.esperar(_SIN_DIALOGO)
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
    # Primero se descarga y después se decodifica.
    pagina.esperar("!!window.seguir")
    assert not pagina.esta("Cancelar")
    pagina.evaluar("window.seguir()")
    pagina.esperar_texto("Transportada (+2")


def test_pulsar_muchas_veces_no_repite_nada(aplicacion):
    app, pagina = aplicacion, aplicacion.pagina
    app.canciones += [app.crear_cancion()] * 5
    pagina.pulsar("Nuevo proyecto…", veces=5)
    pagina.pulsar("Elegir canción…", veces=5)
    pagina.pulsar("Crear proyecto", veces=5)
    pagina.esperar(_SIN_DIALOGO)
    pagina.esperar_texto("Reproducir")
    pagina.esperar("!document.querySelector('progress')")
    # Al cerrarse el diálogo se puede elegir otra, pero no mientras está abierto.
    assert len(app.canciones) < 5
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
    app.reproducir()
    app.abrir(app.crear_cancion("Otra.wav", segundos=8, semilla=2))
    texto = pagina.texto()
    assert "Canción de prueba" not in texto
    assert "Otra (0:08)" in texto
    assert "Transportada" not in texto
    assert "0 semitonos" in texto
    assert "−0:02 / 0:08" in texto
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
    assert "0:06 / 0:06" in pagina.texto()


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
    app.pedir_proyecto(app.crear_cancion("Otra.wav", segundos=8, semilla=2))
    pagina.esperar_texto("Otra (0:08)")
    pagina.fijar_tono(3)
    pagina.pulsar("Transportar")
    pagina.esperar_texto("Transportada (+3", 60)
    # El guardado sigue en marcha y se ve: no vale esperar a que no haya ninguna barra.
    pagina.esperar("!!document.querySelector('progress')")
    seguir.set()
    pagina.esperar(f"({_ACTIVO})('Guardar el audio transportado…')")
    assert (app.carpeta / "de la primera.wav").read_bytes() == esperado


def test_todo_se_puede_hacer_con_el_teclado(aplicacion):
    app, pagina = aplicacion, aplicacion.pagina
    app.canciones.append(app.crear_cancion())
    pagina.enfocar("Nuevo proyecto…")
    pagina.teclear("Enter")
    # Se empieza en el nombre, y con Intro se crea desde él.
    assert pagina.evaluar("document.activeElement.type") == "text"
    pagina.pedir("Input.insertText", text="Con el teclado")
    pagina.enfocar("Elegir canción…")
    pagina.teclear("Enter")
    pagina.esperar_texto("Canción de prueba.wav")
    pagina.enfocar("Nombre")
    pagina.teclear("Enter")
    pagina.esperar(_SIN_DIALOGO)
    pagina.esperar_texto("Reproducir")
    assert pagina.evaluar("document.querySelector('.campo input').value") == "Con el teclado"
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
    assert pagina.evaluar("""document.activeElement.ariaLabel
      ?? document.activeElement.textContent""") in (
        "Guardar el audio transportado…",
        "Forma de onda",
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
        escribir_tempo(pagina, "97,3")
        esperar_piano_roll(pagina)
        pulsar_nota(pagina, 1, 61)
        pagina.esperar_texto("Hay 1 nota sin tubo")
        pagina.evaluar("document.querySelector('details').open = true")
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
    pagina.esperar("document.querySelector('.reproductor canvas')?.width > 300")
    # Un punto de la esquina, donde solo hay fondo.
    contexto = "document.querySelector('.reproductor canvas').getContext('2d')"
    esquina = f"{contexto}.getImageData(3, 3, 1, 1).data[0]"
    pagina.esperar(f"{esquina} > 0 && {esquina} < 60")
    pagina.pulsar("Blanco")
    pagina.esperar(f"{esquina} > 240")
    pagina.pulsar("Oscuro")
    pagina.esperar(f"{esquina} < 60")


def _preparar_exportacion(pagina):
    pagina.pulsar("720p")
    pagina.pulsar("30")


def _exportar(app, nombre):
    destino = app.carpeta / nombre
    app.destinos.append(destino)
    app.pagina.pulsar("Exportar vídeo…")
    app.pagina.esperar_texto(nombre, 180)
    return destino


def test_la_demostracion_sustituye_a_la_cancion_y_se_exporta(aplicacion):
    app, pagina = aplicacion, aplicacion.pagina
    app.abrir()
    app.transportar()
    app.reproducir()
    pagina.pulsar("Abrir la demostración")
    app.no_guardar()
    pagina.esperar_texto("Himno de la alegría")
    # La anterior se ha callado, y no queda nada de ella.
    assert pagina.esta("Reproducir")
    assert "Transportada" not in pagina.texto()
    assert "Canción de prueba" not in pagina.texto()
    audio = app.guardados()[-1]

    _preparar_exportacion(pagina)
    app.destinos.append(None)
    pagina.pulsar("Exportar vídeo…")
    app.esperar_dialogos()
    pagina.esperar(f"({_ACTIVO})('Exportar vídeo…')")
    destino = app.carpeta / "Mi vídeo.mp4"
    destino.write_bytes(b"lo que habia")
    app.destinos.append(destino)
    pagina.pulsar("Exportar vídeo…")
    pagina.esperar_texto("de 1")
    pagina.pulsar("Cancelar", veces=2)
    pagina.esperar_texto("Exportación cancelada.")
    assert destino.read_bytes() == b"lo que habia"
    _exportar(app, "Mi vídeo.mp4")
    analisis = analizar_video(destino)
    assert analisis["pistas"] == ["video", "audio"]
    assert (analisis["alto"], analisis["fps"]) == (720, 30)
    retraso, _ = medir_retraso(destino, audio)
    assert retraso == pytest.approx(2, abs=0.001)
    assert [ruta.name for ruta in app.temporales.rglob("*.mp4")] == []


SIN_WEBCODECS = "delete window.VideoEncoder;"


@pytest.mark.parametrize("via", ["webcodecs", "ffmpeg"])
@pytest.mark.parametrize("extension", ["wav", "mp3", "flac", "ogg"])
def test_una_cancion_propia_se_ve_y_se_exporta(aplicacion, monkeypatch, extension, via):
    app, pagina = aplicacion, aplicacion.pagina
    con_ffmpeg = []
    original = modulo_puente.codificar_video

    def codificar(*argumentos, **opciones):
        con_ffmpeg.append(1)
        return original(*argumentos, **opciones)

    monkeypatch.setattr(modulo_puente, "codificar_video", codificar)
    if via == "ffmpeg":
        cargar(pagina, app.direccion, SIN_WEBCODECS)
    ruta = app.crear_cancion("Mía.wav", segundos=3.3)
    if extension != "wav":
        origen, ruta = ruta, ruta.with_suffix(f".{extension}")
        orden = [buscar_programa("ffmpeg"), "-v", "error", "-i", origen, "-b:a", "256k", ruta]
        subprocess.run(orden, check=True, timeout=60)
    app.abrir(ruta)
    # Se ven los ocho tubos aunque no haya notas.
    pagina.esperar("document.querySelector('.reproductor canvas')?.width > 300")
    pagina.esperar(f"({_COLORES}) > 6")
    _preparar_exportacion(pagina)
    [sin_cambiar] = app.guardados()

    propio = _exportar(app, "Original.mp4")
    assert app.propuestos == ["Mía.mp4"]
    app.transportar(2)
    transportada = app.guardados()[-1]
    assert "es la transportada (+2 semitonos)" in pagina.texto()
    otro = _exportar(app, "Subida.mp4")
    assert len(con_ffmpeg) == (2 if via == "ffmpeg" else 0)

    parejas = (propio, sin_cambiar, transportada), (otro, transportada, sin_cambiar)
    for video, suyo, ajeno in parejas:
        analisis = analizar_video(video)
        assert analisis["pistas"] == ["video", "audio"]
        esperada = _duracion(suyo) + 2
        assert float(analisis["duracion"]) == pytest.approx(esperada, abs=1 / 30 + 0.001)
        retraso, _ = medir_retraso(video, suyo)
        assert retraso == pytest.approx(2, abs=0.001)
        # Suena la elegida, no la otra. No llega a 1 porque la canción es ruido, y al comprimirla
        # se pierde lo que pasa de unos 17,5 kHz de sus 24: queda la raíz de 17,5 / 24, 0,85.
        assert _parecido(video, suyo) > 0.8 > 0.4 > _parecido(video, ajeno)


def _parecido(video, audio):
    """Lo que se parece un trozo del vídeo al mismo de la canción, de 0 a 1."""
    desde, cuantas = FRECUENCIA, FRECUENCIA // 2
    trozo = decodificar(video)[desde + 2 * FRECUENCIA :][:cuantas]
    suyo = decodificar(audio)[desde:][:cuantas]
    return float(trozo @ suyo / (np.linalg.norm(trozo) * np.linalg.norm(suyo)))


def _duracion(ruta):
    with wave.open(str(ruta), "rb") as archivo:
        return archivo.getnframes() / archivo.getframerate()


# Cuántos colores vivos y distintos hay a media altura de los tubos.
_COLORES = """(() => {
  const { width, height } = document.querySelector(".reproductor canvas");
  const contexto = document.querySelector(".reproductor canvas").getContext("2d");
  const colores = new Set();
  for (const fila of [0.8, 0.85, 0.9]) {
    const { data } = contexto.getImageData(0, Math.round(height * fila), width, 1);
    for (let i = 0; i < data.length; i += 4) {
      const [r, g, b] = data.subarray(i, i + 3);
      const viveza = Math.max(r, g, b) - Math.min(r, g, b);
      if (viveza > 90) colores.add([r, g, b].map((c) => c >> 6).join());
    }
  }
  return colores.size;
})()"""


def test_el_titulo_se_cambia_y_llega_al_video(aplicacion):
    app, pagina = aplicacion, aplicacion.pagina
    app.abrir()
    pagina.pulsar("Título del vídeo")
    pagina.evaluar("document.activeElement.select()")
    pagina.pedir("Input.insertText", text="Canción de 3.º B")
    pagina.esperar("!!document.querySelector('[aria-label=\"Animación de Canción de 3.º B\"]')")
    app.destinos.append(None)
    pagina.pulsar("Exportar vídeo…")
    app.esperar_dialogos()
    assert app.propuestos == ["Canción de 3.º B.mp4"]
    # El nombre del archivo sigue a la vista.
    assert "Canción de prueba" in pagina.texto()


TEMPO = 97.3
PULSO = 60 / TEMPO
COMPAS_1 = 0.4


def _crear_golpes(app, segundos, retraso):
    """Silencio con un golpe seco en cada pulso, `retraso` segundos después de su sitio."""
    onda = np.zeros((round(segundos * FRECUENCIA), 2), "<i2")
    for i in range(int((segundos - COMPAS_1 - retraso - 0.1) / PULSO)):
        desde = round((COMPAS_1 + i * PULSO + retraso) * FRECUENCIA)
        onda[desde : desde + 200] = 9000
    ruta = app.carpeta / "Golpes.wav"
    with wave.open(str(ruta), "wb") as archivo:
        archivo.setparams((2, 2, FRECUENCIA, 0, "NONE", ""))
        archivo.writeframes(onda.tobytes())
    return ruta


def test_el_metronomo_coincide_con_la_cuadricula(aplicacion):
    """Los golpes de la canción van justo a mitad de cada pulso: así se distinguen los clics."""
    app, pagina = aplicacion, aplicacion.pagina
    app.grabar()
    app.abrir(_crear_golpes(app, 240, PULSO / 2))
    situar(pagina, COMPAS_1)
    pagina.pulsar("El compás 1 empieza aquí")
    escribir_tempo(pagina, "97,3")
    pagina.pulsar("Metrónomo sobre la canción. No sale en el vídeo.")
    marcado = pagina.evaluar("Number(document.querySelector('.marco').ariaValueNow)")
    for desde in (0.2, 233):
        situar(pagina, desde)
        pagina.evaluar("window.grabado.length = 0")
        pagina.pulsar("Reproducir la canción")
        time.sleep(5)
        pagina.pulsar("Pausar la canción")
        time.sleep(0.3)
        ataques = _ataques(app.leer_grabado()[:, 0])
        assert len(ataques) >= 12
        entre = np.diff(ataques)
        # La marca se ha puesto con las flechas, y puede no caer justo en 0,4.
        desvio = marcado - COMPAS_1
        errores = [min(abs(e - PULSO / 2 - desvio), abs(e - PULSO / 2 + desvio)) for e in entre]
        print(f"Desde {desde} s: {len(ataques)} golpes, error máximo {max(errores) * 1000:.2f} ms")
        assert max(errores) < 0.005


def _ataques(onda):
    """Segundos en los que empieza cada sonido después de un silencio."""
    suena = np.flatnonzero(np.abs(onda) > 0.02)
    primeros = suena[np.diff(suena, prepend=-FRECUENCIA) > FRECUENCIA // 10]
    return primeros / FRECUENCIA


def test_se_ajusta_el_tempo_marcando_compases(aplicacion, monkeypatch):
    """Partiendo de un tempo redondo, como el que se marca a mano."""
    app, pagina = aplicacion, aplicacion.pagina
    ritmos = []
    original = modulo_puente.componer_escena

    def componer(titulo, tubos, partitura, *resto):
        ritmos.append(partitura.ritmo)
        return original(titulo, tubos, partitura, *resto)

    monkeypatch.setattr(modulo_puente, "componer_escena", componer)
    app.abrir(_crear_golpes(app, 240, 0))
    assert "Reproduce la canción y pulsa «Marcar el ritmo»" in pagina.texto()
    escribir_tempo(pagina, "97")
    pagina.esperar_texto("Tempo aproximado")
    situar(pagina, COMPAS_1)
    pagina.pulsar("El compás 1 empieza aquí")

    ultimo = COMPAS_1 + 96 * 4 * PULSO
    situar(pagina, ultimo)
    pagina.pulsar("Aquí empieza otro compás")
    pagina.esperar_texto("todavía no se sabe cuántos compases")
    for compases in (30, 96):
        situar(pagina, COMPAS_1 + compases * 4 * PULSO)
        antes = len(ritmos)
        pagina.pulsar("Aquí empieza otro compás")
        fin = time.monotonic() + 10
        while len(ritmos) == antes:
            assert time.monotonic() < fin
            time.sleep(0.02)
    pagina.esperar_texto("Tempo ajustado")
    assert not pagina.evaluar("document.querySelector('.aviso')?.innerText ?? ''")
    ritmo = ritmos[-1]
    final = ritmo.compas_1 + 387 * 60 / ritmo.negras_por_minuto
    error = abs(final - COMPAS_1 - 387 * PULSO)
    print(f"{ritmo.negras_por_minuto:.4f} pulsos, el último a {error * 1000:.1f} ms de su sitio")
    assert error < 0.030
    if captura := os.environ.get("TUBOS_CAPTURAS"):
        for _ in range(5):
            pagina.pulsar("Acercar")
        imagen = pagina.pedir("Page.captureScreenshot", captureBeyondViewport=True)["data"]
        Path(captura, "ritmo.png").write_bytes(base64.b64decode(imagen))


@pytest.fixture
def buscar_el_ritmo(aplicacion, monkeypatch):
    monkeypatch.setattr(modulo_puente, "detectar_ritmo", detectar_ritmo)


def test_al_abrir_una_cancion_ya_esta_su_ritmo(aplicacion, buscar_el_ritmo):
    app, pagina = aplicacion, aplicacion.pagina
    cancion = crear("pop", 97.3, 40, semilla=7)
    app.abrir(cancion.guardar(app.carpeta / "Pop.wav"))
    pagina.esperar_texto("Ritmo detectado")
    tempo = "document.querySelector('.tempo input').value"
    assert float(pagina.evaluar(tempo).replace(",", ".")) == pytest.approx(97.3, abs=0.03)
    # Se pueden escribir notas sin marcar nada.
    esperar_piano_roll(pagina)
    if captura := os.environ.get("TUBOS_CAPTURAS"):
        pagina.evaluar("document.querySelector('.marco').scrollIntoView()")
        _capturar(pagina, Path(captura) / "ritmo-detectado.png")
    antes = pagina.evaluar(tempo)
    assert not pagina.esta("Volver al ritmo detectado")
    pagina.pulsar("Doble de tempo")
    pagina.esperar(f"{tempo}.startsWith('194,')")
    pagina.pulsar("Compás 1 un pulso después")
    pagina.esperar_texto("Tempo ajustado")
    pagina.pulsar("Volver al ritmo detectado")
    pagina.esperar(f"{tempo} === '{antes}'")
    pagina.esperar_texto("Ritmo detectado")


def test_se_crea_un_proyecto_con_su_nombre_y_su_compas(aplicacion, buscar_el_ritmo):
    app, pagina = aplicacion, aplicacion.pagina
    _capturar_si_se_pide(pagina, "inicio.png")
    # Al abrir la aplicación ya se puede.
    assert pagina.esta("Nuevo proyecto…")
    pagina.pulsar("Nuevo proyecto…")
    assert not pagina.esta("Crear proyecto")
    pagina.escribir("Nombre", "El vals de 3.º")
    assert not pagina.evaluar(_SIN_DIALOGO)
    _capturar_si_se_pide(pagina, "nuevo-vacio.png")
    vals = crear("vals", 112, 40, semilla=7)
    app.elegir_cancion(vals.guardar(app.carpeta / "pista 03.wav"))
    pagina.pulsar("3/4", dentro="dialog")
    _capturar_si_se_pide(pagina, "nuevo-lleno.png")
    pagina.pulsar("Crear proyecto")
    pagina.esperar(_SIN_DIALOGO)
    pagina.esperar_texto("Ritmo detectado")
    assert "pista 03" in pagina.texto()
    assert pagina.esta("Volver al ritmo detectado") is False
    elegido = "document.querySelector('[name=compas]:checked').parentElement.innerText"
    assert pagina.evaluar(elegido) == "3/4"
    assert pagina.evaluar("document.querySelector('.campo input').value") == "El vals de 3.º"
    app.destinos.append(None)
    pagina.pulsar("Guardar…")
    app.esperar_dialogos()
    assert app.propuestos == ["El vals de 3.º.tubos"]


def test_si_el_tempo_cambia_se_explica(aplicacion, buscar_el_ritmo):
    app, pagina = aplicacion, aplicacion.pagina
    cancion = crear("pop", 108, 40, 7, lambda parte: 1 + 0.08 * parte)
    app.abrir(cancion.guardar(app.carpeta / "Acelera.wav"))
    pagina.esperar_texto("El tempo de esta canción parece cambiar")
    assert "Marca antes el ritmo" in pagina.texto()
    escribir_tempo(pagina, "110")
    pagina.esperar_texto("Tempo aproximado")


def test_marcar_el_ritmo_con_el_raton_y_con_el_teclado(aplicacion):
    app, pagina = aplicacion, aplicacion.pagina
    app.abrir()
    pagina.pulsar("Reproducir la canción")
    pagina.pulsar("Marcar el ritmo")
    pagina.esperar_texto("Sigue marcando…")
    for _ in range(7):
        time.sleep(0.5)
        pagina.teclear(" ")
    pagina.esperar_texto("Tempo aproximado")
    valor = "document.querySelector('.tempo input').value"
    # Lo que tarda cada orden se suma al medio segundo.
    assert 80 < float(pagina.evaluar(valor).replace(",", ".")) <= 121
    escribir_tempo(pagina, "mucho")
    pagina.esperar_texto("Escribe un número entre 20 y 300.")
    pagina.pulsar("6/8")
    pagina.pulsar("Metrónomo sobre la canción. No sale en el vídeo.")
    pagina.pulsar("Pausar la canción")


def test_un_video_con_las_notas_escritas_a_mano_va_sincronizado(aplicacion):
    """La mitad se escribe con el ratón y la otra mitad con el teclado."""
    app, pagina = aplicacion, aplicacion.pagina
    alturas = [60, 64, 67, 72, 71, 69, 65, 62] * 2
    pulso, silencio = 60 / 97, 0.5
    sonidos = [Sonido(i * TICKS_POR_NEGRA, 240, midi, TUBO) for i, midi in enumerate(alturas)]
    tempo = MapaTempo([CambioTempo(0, 97)])
    musica = sintetizar(sonidos, tempo, (len(alturas) + 1) * TICKS_POR_NEGRA)
    onda = np.concatenate([np.zeros(round(silencio * FRECUENCIA)), musica]).astype("<i2")
    ruta = app.carpeta / "Escala.wav"
    with wave.open(str(ruta), "wb") as archivo:
        archivo.setparams((1, 2, FRECUENCIA, 0, "NONE", ""))
        archivo.writeframes(onda.tobytes())
    app.abrir(ruta)
    assert "Marca antes el ritmo" in pagina.texto()
    escribir_tempo(pagina, "97")
    pagina.evaluar("document.querySelector('.marco').focus()")
    pagina.teclear("Home")
    pagina.teclear("ArrowRight", 50)
    pagina.pulsar("El compás 1 empieza aquí")
    pagina.esperar_texto("Todavía no hay notas")
    esperar_piano_roll(pagina)

    for i, midi in enumerate(alturas[:8]):
        pulsar_nota(pagina, silencio + (i + 0.5) * pulso, midi)
        pagina.esperar_texto(f"{i + 1} nota")
    pagina.teclear("Escape")
    anterior = alturas[7]
    for i, midi in enumerate(alturas[8:], 9):
        pagina.teclear("ArrowRight")
        pasos = midi - anterior
        pagina.teclear("ArrowUp" if pasos > 0 else "ArrowDown", abs(pasos))
        pagina.teclear("Enter")
        pagina.esperar_texto(f"{i} notas")
        anterior = midi
    # Una nota de más, sin tubo: se avisa y no sale.
    pulsar_nota(pagina, silencio + 0.5 * pulso, 61)
    pagina.esperar("document.body.innerText.split('Hay 1 nota sin tubo').length === 3")

    if captura := os.environ.get("TUBOS_CAPTURAS"):
        imagen = pagina.pedir("Page.captureScreenshot", captureBeyondViewport=True)["data"]
        Path(captura, "notas.png").write_bytes(base64.b64decode(imagen))
    pagina.pulsar("720p")
    medida = verificar(_exportar(app, "Con mis notas.mp4"))
    print(describir(medida))
    assert medida.fallos == []
    assert len(medida.desfases) == len(alturas)


def _tono_de(onda, desde, hasta):
    """La nota MIDI más fuerte de ese trozo."""
    trozo = onda[round(desde * FRECUENCIA) : round(hasta * FRECUENCIA)]
    espectro = np.abs(np.fft.rfft(trozo * np.hanning(len(trozo)), 1 << 18))
    espectro[: round(200 * (1 << 18) / FRECUENCIA)] = 0
    return 69 + 12 * np.log2(espectro.argmax() * FRECUENCIA / (1 << 18) / 440)


def test_una_melodia_en_re_mayor_se_arregla_con_un_boton(aplicacion, monkeypatch):
    app, pagina = aplicacion, aplicacion.pagina
    escenas = []
    original = modulo_puente.componer_escena

    def componer(*argumentos):
        escenas.append(original(*argumentos))
        return escenas[-1]

    monkeypatch.setattr(modulo_puente, "componer_escena", componer)
    alturas = [62, 64, 66, 67, 69, 71, 73, 74]
    t = np.arange(FRECUENCIA) / FRECUENCIA
    notas = [np.sin(2 * np.pi * 440 * 2 ** ((m - 69) / 12) * t) * np.exp(-2 * t) for m in alturas]
    onda = (np.concatenate([*notas, np.zeros(3 * FRECUENCIA)]) * 12_000).astype("<i2")
    ruta = app.carpeta / "En Re.wav"
    with wave.open(str(ruta), "wb") as archivo:
        archivo.setparams((1, 2, FRECUENCIA, 0, "NONE", ""))
        archivo.writeframes(onda.tobytes())
    app.abrir(ruta)
    escribir_tempo(pagina, "60")
    esperar_piano_roll(pagina)
    for i, midi in enumerate(alturas):
        pulsar_nota(pagina, i + 0.5, midi)
        pagina.esperar_texto(f"{i + 1} nota")
    pagina.esperar_texto("Hay 3 notas sin tubo")
    assert "Con −2 semitonos caben todas." in pagina.texto()
    if carpeta := os.environ.get("TUBOS_CAPTURAS"):
        pagina.evaluar("document.querySelector('.tonos').closest('details').open = true")
        pagina.evaluar("document.querySelector('.atencion').scrollIntoView()")
        _capturar(pagina, Path(carpeta) / "sin-tubo.png")

    pagina.pulsar("Cambiar al mejor tono (−2)")
    pagina.esperar("!/sin tubo/.test(document.body.innerText)", 60)
    pagina.esperar_texto("Transportada (−2")
    fin = time.monotonic() + 10
    while len(escenas[-1].golpes) != len(alturas):
        assert time.monotonic() < fin
        time.sleep(0.02)
    # Lo que suena y lo que se golpea es la misma nota, en el mismo instante.
    with wave.open(str(app.guardados()[-1])) as archivo:
        canales = archivo.getnchannels()
        assert (archivo.getframerate(), archivo.getsampwidth()) == (FRECUENCIA, 2)
        audio = np.frombuffer(archivo.readframes(archivo.getnframes()), "<i2")[::canales] / 32768
    for i, golpe in enumerate(escenas[-1].golpes):
        assert golpe.t == pytest.approx(i, abs=0.002)
        assert golpe.midi == alturas[i] - 2
        assert _tono_de(audio, golpe.t + 0.1, golpe.t + 0.9) == pytest.approx(golpe.midi, abs=0.1)


def test_anadir_y_quitar_tubos(aplicacion):
    app, pagina = aplicacion, aplicacion.pagina
    app.abrir()
    escribir_tempo(pagina, "60")
    esperar_piano_roll(pagina)
    for i, midi in enumerate((61, 74)):
        pulsar_nota(pagina, i + 0.5, midi)
        pagina.esperar_texto(f"{i + 1} nota")
    pagina.esperar_texto("Hay 2 notas sin tubo")
    antes = _dibujo(pagina)

    # Las dos sin tubo se arreglan añadiéndolos.
    pagina.pulsar("Añadir los tubos que faltan (2)")
    pagina.esperar_texto("Hay 10 tubos.")
    pagina.esperar("!/sin tubo/.test(document.body.innerText)")
    assert _dibujo(pagina) != antes
    pagina.pulsar("Dejar los ocho de partida")
    pagina.esperar_texto("Hay 8 tubos.")
    assert _dibujo(pagina) == antes

    # O cambiando de octava las elegidas: Re5 baja a Re4 y Do♯ sigue sin tubo.
    pagina.pulsar("Elegir las que no tienen tubo")
    pagina.esperar_texto("2 notas elegidas")
    pagina.pulsar("Bajar una octava")
    pagina.esperar_texto("Hay 1 nota sin tubo")

    pagina.pulsar("Añadir sostenidos")
    pagina.esperar_texto("Hay 13 tubos.")
    puestos = "[...document.querySelectorAll('.cuales [aria-pressed=true]')].map(b => b.innerText)"
    pagina.evaluar("document.querySelector('.cuales').closest('details').open = true")
    assert pagina.evaluar(puestos)[:2] == ["Do4", "Do♯4"]
    pagina.pulsar("Tubo de Do3")
    pagina.esperar_texto("Hay 14 tubos.")
    pagina.pulsar("Tubo de Do3")
    pagina.esperar_texto("Hay 13 tubos.")
    pagina.esperar("document.querySelectorAll('.tubos li').length === 13")
    nombre = "document.querySelector('[aria-label=\"Nombre del tubo 2\"]').value"
    assert pagina.evaluar(nombre) == "Do#"
    if carpeta := os.environ.get("TUBOS_CAPTURAS"):
        pagina.evaluar("document.querySelector('.grupos').scrollIntoView()")
        _capturar(pagina, Path(carpeta) / "trece.png")
    antes = _dibujo(pagina)

    ruta = app.carpeta / "Trece.tubos"
    app.destinos.append(ruta)
    pagina.teclear("s", con=CONTROL)
    pagina.esperar_texto("Trece.tubos: guardado")
    pagina.pulsar("Dejar los ocho de partida")
    pagina.esperar_texto("Hay 8 tubos.")
    pagina.esperar_texto("hay cambios sin guardar")
    app.proyectos.append(ruta)
    pagina.pulsar("Abrir proyecto…")
    pagina.pulsar("No guardar")
    pagina.esperar_texto("Hay 13 tubos.", 60)
    assert _dibujo(pagina) == antes

    # Los tubos son del aula: una canción nueva sale con los que hay.
    app.abrir(app.crear_cancion("Otra.wav", semilla=2))
    assert "Hay 13 tubos." in pagina.texto()
    pagina.esperar("document.querySelectorAll('.tubos li').length === 13")


def test_editar_deshacer_y_rehacer_en_la_pantalla(aplicacion, monkeypatch):
    app, pagina = aplicacion, aplicacion.pagina
    notas = [[]]
    original = modulo_puente.componer_escena

    def componer(titulo, tubos, partitura, *resto):
        notas.append([(n.tick, n.midi, n.duracion) for n in partitura.notas])
        return original(titulo, tubos, partitura, *resto)

    monkeypatch.setattr(modulo_puente, "componer_escena", componer)

    def esperar(*esperadas):
        fin = time.monotonic() + 10
        while notas[-1] != list(esperadas):
            assert time.monotonic() < fin, notas[-1]
            time.sleep(0.02)

    app.abrir()
    escribir_tempo(pagina, "60")
    esperar_piano_roll(pagina)
    pulsar_nota(pagina, 1.5, 67)
    esperar((480, 67, 480))

    def en(segundos, midi):
        return punto_del_piano_roll(pagina, segundos, midi)

    arrastrar(pagina, en(1.5, 67), en(3.5, 65))
    esperar((1440, 65, 480))
    arrastrar(pagina, en(3.98, 65), en(5.1, 65))
    esperar((1440, 65, 960))
    pagina.teclear("d", con=CONTROL)
    esperar((1440, 65, 960), (2400, 65, 960))
    arrastrar(pagina, en(2.5, 70), en(7.5, 60), con=MAYUSCULAS)
    pagina.esperar_texto("2 notas elegidas")
    pagina.teclear("ArrowUp", con=CONTROL)
    esperar((1440, 77, 960), (2400, 77, 960))
    pagina.teclear("z", 2, con=CONTROL)
    esperar((1440, 65, 960))
    # Al subir de octava, la vista ha subido una fila.
    pulsar_nota(pagina, 3.5, 64, boton="right")
    esperar()
    pagina.teclear("z", 4, con=CONTROL)
    pagina.esperar("""[...document.querySelectorAll("button")]
      .find((b) => b.textContent === "Deshacer").disabled""")
    esperar()
    pagina.pulsar("Rehacer")
    esperar((480, 67, 480))
    pulsar_nota(pagina, 1.5, 66)
    pagina.esperar_texto("1 nota elegida")
    pagina.teclear("Delete")
    esperar()


def test_ampliada_y_en_pausa_se_puede_ver_otro_trozo(aplicacion):
    app, pagina = aplicacion, aplicacion.pagina
    app.abrir()
    escribir_tempo(pagina, "60")
    pagina.pulsar("Acercar")
    pagina.pulsar("Acercar")
    for nombre in ("Trozo que se ve", "Trozo del piano roll que se ve"):
        barra = f"document.querySelector('[aria-label=\"{nombre}\"]')"
        pagina.evaluar(f"{barra}.focus()")
        pagina.teclear("End")
        time.sleep(0.2)
        assert pagina.evaluar(f"{barra}.valueAsNumber / {barra}.max") > 0.99


def _borrar_grabado(pagina):
    """Antes espera a que se apague la última nota escrita, que suena un segundo."""
    time.sleep(1.2)
    pagina.evaluar("window.grabado.length = 0")


def _preparar_ensayo(app, tempo):
    """Una canción con golpes, el compás 1 en su sitio y el piano roll en semicorcheas.

    Así cada nota deja silencio antes del golpe siguiente.
    """
    pagina = app.pagina
    app.grabar()
    app.abrir(_crear_golpes(app, 12, PULSO / 2))
    escribir_tempo(pagina, tempo)
    pagina.evaluar("document.querySelector('.marco').focus()")
    pagina.teclear("Home")
    pagina.teclear("ArrowRight", 40)
    pagina.pulsar("El compás 1 empieza aquí")
    esperar_piano_roll(pagina)
    pagina.evaluar("document.querySelector('.herramientas select').focus()")
    pagina.teclear("ArrowDown", 2)
    pagina.evaluar("document.querySelector('.piano-roll').focus()")


def test_se_oye_la_cancion_las_notas_o_las_dos(aplicacion):
    """Los golpes de la canción van a mitad de cada pulso, y las notas, al principio."""
    app, pagina = aplicacion, aplicacion.pagina
    _preparar_ensayo(app, "97,3")
    for i in range(8):
        pagina.teclear("Enter")
        pagina.esperar_texto(f"{i + 1} nota")
        pagina.teclear("ArrowRight", 4)
    for nombre, separacion, minimo in (
        ("Solo la canción", PULSO, 4),
        ("Solo las notas", PULSO, 5),
        ("Las dos", PULSO / 2, 9),
    ):
        pagina.pulsar(nombre)
        pagina.evaluar("document.querySelector('.marco').focus()")
        pagina.teclear("Home")
        _borrar_grabado(pagina)
        pagina.pulsar("Reproducir en el piano roll")
        time.sleep(3.6)
        pagina.pulsar("Pausar en el piano roll")
        time.sleep(0.3)
        ataques = _ataques(app.leer_grabado()[:, 0])
        error = np.abs(np.diff(ataques) - separacion).max()
        print(f"{nombre}: {len(ataques)} golpes, error máximo {error * 1000:.2f} ms")
        assert len(ataques) >= minimo
        assert error < 0.005


def test_repetir_un_trozo_50_veces_no_acumula_desfase(aplicacion):
    """En el trozo hay una nota al principio y, después, un golpe de la canción."""
    app, pagina = aplicacion, aplicacion.pagina
    _preparar_ensayo(app, "240")
    pagina.teclear("Enter")
    pagina.esperar_texto("1 nota.")
    # Dos pulsos de un cuarto de segundo, arrastrando por la regla.
    desde, hasta = (punto_del_piano_roll(pagina, COMPAS_1 + t, 76) for t in (0.05, 0.45))
    for punto in (desde, hasta):
        punto["y"] -= 40
    arrastrar(pagina, desde, hasta)
    pagina.esperar_texto("Se repite desde el compás 1, pulso 1, hasta el compás 1, pulso 3.")
    _borrar_grabado(pagina)
    pagina.pulsar("Reproducir en el piano roll")
    time.sleep(26)
    pagina.pulsar("Pausar en el piano roll")
    time.sleep(0.3)
    ataques = _ataques(app.leer_grabado()[:, 0])
    ataques = ataques[: len(ataques) // 2 * 2]
    vueltas = np.arange(len(ataques) // 2)
    assert len(vueltas) >= 50
    esperados = np.stack([vueltas * 0.5, vueltas * 0.5 + PULSO / 2], axis=1)
    errores = 1000 * np.abs(ataques.reshape(-1, 2) - ataques[0] - esperados)
    print(f"{len(vueltas)} vueltas: {errores[0].max():.2f} ms de error en la primera, "
          f"{errores[-1].max():.2f} en la última y {errores.max():.2f} como mucho")  # fmt: skip
    assert errores.max() < 1
    pagina.pulsar("Dejar de repetir")


def test_mas_despacio_las_notas_siguen_con_la_cancion(aplicacion):
    app, pagina = aplicacion, aplicacion.pagina
    _preparar_ensayo(app, "97,3")
    for i in range(4):
        pagina.teclear("Enter")
        pagina.esperar_texto(f"{i + 1} nota")
        pagina.teclear("ArrowRight", 4)
    pagina.pulsar("50 %")
    pagina.esperar("!document.querySelector('progress')", 60)
    assert pagina.evaluar("document.querySelector('[name=velocidad]:checked').parentNode.innerText")
    pagina.evaluar("document.querySelector('.marco').focus()")
    pagina.teclear("Home")
    _borrar_grabado(pagina)
    pagina.pulsar("Reproducir en el piano roll")
    time.sleep(5)
    pagina.pulsar("Pausar en el piano roll")
    posicion = pagina.evaluar("Number(document.querySelector('.marco').ariaValueNow)")
    time.sleep(0.3)
    ataques = _ataques(app.leer_grabado()[:, 0])
    assert 2.2 < posicion < 2.9
    # Nota, golpe, nota, golpe… al doble de distancia.
    notas, golpes = ataques[0::2][:3], ataques[1::2][:3]
    assert np.abs(np.diff(notas) - 2 * PULSO).max() < 0.001
    desfase = np.abs(golpes - notas - PULSO).max()
    print(f"Al 50 %, la canción se separa de las notas {desfase * 1000:.1f} ms como mucho")
    assert desfase < 0.02


def test_el_piano_suena_al_pulsarlo_y_las_notas_al_ponerlas(aplicacion):
    app, pagina = aplicacion, aplicacion.pagina
    app.grabar()
    app.abrir(_crear_golpes(app, 12, PULSO / 2))
    escribir_tempo(pagina, "60")
    esperar_piano_roll(pagina)

    def medir(accion):
        pagina.evaluar("window.grabado.length = 0")
        accion()
        time.sleep(0.8)
        onda = app.leer_grabado()[:, 0]
        suena = np.flatnonzero(np.abs(onda) > 0.01)
        if not len(suena):
            return None
        trozo = onda[suena[0] :][: FRECUENCIA // 2]
        espectro = np.abs(np.fft.rfft(trozo * np.hanning(len(trozo)), 1 << 18))
        return round(69 + 12 * np.log2(np.argmax(espectro) * FRECUENCIA / (1 << 18) / 440), 1)

    tecla = punto_del_piano_roll(pagina, 0, 69)
    tecla["x"] -= 40
    # La primera despierta el sonido.
    arrastrar(pagina, tecla, tecla)
    time.sleep(1.2)
    assert medir(lambda: arrastrar(pagina, tecla, tecla)) == 69
    time.sleep(0.5)
    assert medir(lambda: pulsar_nota(pagina, 2.5, 72)) == 72
    time.sleep(0.5)
    assert medir(lambda: pagina.teclear("ArrowUp")) == 73
    time.sleep(0.5)
    assert medir(lambda: pagina.teclear("ArrowRight")) is None


def _espiar_notas(monkeypatch):
    """La lista de las que se escriben, según llegan a Python: ticks, nota y duración."""
    listas = [[]]
    original = modulo_puente.componer_escena

    def componer(titulo, tubos, partitura, *resto):
        listas.append([(n.tick, n.midi, n.duracion) for n in partitura.notas])
        return original(titulo, tubos, partitura, *resto)

    monkeypatch.setattr(modulo_puente, "componer_escena", componer)
    return listas


def _primera_vez(onda, midi):
    """Segundo en el que empieza esa nota del piano, aunque suene a la vez que otras cosas."""
    t = np.arange(round(0.3 * FRECUENCIA)) / FRECUENCIA
    propia = 2 * np.pi * 440 * 2 ** ((midi - 69) / 12) * t
    forma = sum(
        volumen * np.exp(-t / caida) * np.sin((n + 1) * propia)
        for n, (volumen, caida) in enumerate([(1, 0.6), (0.4, 0.3), (0.2, 0.16), (0.08, 0.09)])
    )
    largo = len(onda) + len(forma)
    espectro = np.fft.rfft(onda, largo) * np.conj(np.fft.rfft(forma, largo))
    parecido = np.fft.irfft(espectro, largo)[: len(onda)]
    # Al repetir vuelve a sonar: vale la primera.
    primera = np.flatnonzero(parecido > 0.7 * parecido.max())[0]
    cerca = parecido[primera : primera + FRECUENCIA // 20]
    return (primera + cerca.argmax()) / FRECUENCIA


@pytest.mark.parametrize("caso", ["normal", "al 50 %", "repitiendo"])
def test_lo_que_se_toca_queda_escrito_donde_suena(aplicacion, monkeypatch, caso):
    """Se compara el tick de cada nota con dónde ha sonado la tecla en lo que se ha oído.

    La tecla suena después de pulsarla y se escribe donde iba la canción al pulsarla: la
    diferencia es lo que tarda la aplicación.
    """
    app, pagina = aplicacion, aplicacion.pagina
    listas = _espiar_notas(monkeypatch)
    _preparar_ensayo(app, "97,3")
    pagina.evaluar("document.querySelector('.herramientas select').focus()")
    pagina.teclear("End")
    velocidad = 1
    if caso == "al 50 %":
        velocidad = 0.5
        pagina.pulsar("50 %")
        pagina.esperar("!document.querySelector('progress')", 60)
    if caso == "repitiendo":
        pagina.pulsar("Repetir un trozo")
        pagina.esperar_texto("Se repite desde el compás 1, pulso 1, hasta el compás 2, pulso 1.")
    _borrar_grabado(pagina)
    pagina.pulsar("Grabar tocando")
    pagina.esperar_texto("Prepárate: 4")
    pagina.esperar_texto("Grabando")
    # Una en cada pulso, en la mitad en la que no hay golpe de la canción.
    entre = PULSO / velocidad
    empieza = time.monotonic() + 0.06
    letras = "asdfghjk" if caso == "repitiendo" else "asdfgh"
    for i, letra in enumerate(letras):
        time.sleep(max(0, empieza + i * entre * 1.01 - time.monotonic()))
        pagina.teclear(letra, durante=0.03)
    pagina.pulsar("Terminar de grabar")
    pagina.esperar_texto(f"{len(letras)} notas.")
    time.sleep(0.3)

    onda = app.leer_grabado()[:, 0]
    fin = time.monotonic() + 10
    while len(listas[-1]) != len(letras):
        assert time.monotonic() < fin, listas[-1]
        time.sleep(0.02)
    escritas = {midi: tick / TICKS_POR_NEGRA for tick, midi, _ in listas[-1]}
    alturas = [60, 62, 64, 65, 67, 69, 71, 72][: len(letras)]
    assert sorted(escritas) == alturas
    # El primer clic de la cuenta va cuatro pulsos antes del compás 1.
    comienzo = _ataques(onda)[0] + 4 * entre
    tocadas = np.array([(_primera_vez(onda, midi) - comienzo) / entre for midi in alturas])
    if caso == "repitiendo":
        tocadas %= 4
    escritas = np.array([escritas[midi] for midi in alturas])
    retrasos = 1000 * (tocadas - escritas) * entre
    salida = pagina.evaluar("1000 * window.contexto.outputLatency")
    print(f"El sistema declara {salida:.1f} ms de salida")
    print(f"{caso}: la tecla suena entre {retrasos.min():.1f} y {retrasos.max():.1f} ms después")
    assert np.abs(retrasos).max() < 30


def test_grabar_una_melodia_y_deshacerla(aplicacion, monkeypatch):
    app, pagina = aplicacion, aplicacion.pagina
    listas = _espiar_notas(monkeypatch)
    app.abrir()
    escribir_tempo(pagina, "120")
    esperar_piano_roll(pagina)
    pulsar_nota(pagina, 5.1, 60)
    pagina.esperar_texto("1 nota.")
    antes = listas[-1]

    # Sin grabar, las teclas tocan pero no escriben.
    pagina.evaluar("document.querySelector('.piano-roll').focus()")
    pagina.teclear("a")
    pagina.teclear("x")
    pagina.evaluar("document.querySelectorAll('.ayuda').forEach((e) => (e.open = true))")
    pagina.esperar_texto("Suenan de Do5 a Mi6.")
    pagina.teclear("z")
    pagina.esperar_texto("Suenan de Do4 a Mi5.")

    pagina.pulsar("Grabar tocando")
    pagina.esperar_texto("Grabando")
    for i, letra in enumerate("asdf"):
        pagina.teclear(letra, durante=0.2)
        pagina.esperar_texto(f"{i + 1} {'notas' if i else 'nota'} en la toma")
        if i == 2 and (carpeta := os.environ.get("TUBOS_CAPTURAS")):
            _capturar(pagina, Path(carpeta) / "grabando.png")
        time.sleep(0.5)
    assert listas[-1] == antes
    pagina.teclear(" ")
    pagina.esperar_texto("5 notas.")
    pagina.esperar_texto("4 notas elegidas")
    fin = time.monotonic() + 10
    while len(listas[-1]) != 5:
        assert time.monotonic() < fin
        time.sleep(0.02)
    assert [midi for _, midi, _ in listas[-1][:4]] == [60, 62, 64, 65]
    assert all(tick % 480 == 0 and duracion == 480 for tick, _, duracion in listas[-1])
    pagina.teclear("z", con=CONTROL)
    pagina.esperar_texto("1 nota.")

    # Con una toma a medias, abrir otra cosa pregunta y no la pierde sin avisar.
    app.destinos.append(app.carpeta / "Antes.tubos")
    pagina.teclear("s", con=CONTROL)
    pagina.esperar_texto("Antes.tubos: guardado")
    pagina.pulsar("Grabar tocando")
    pagina.esperar_texto("Grabando")
    pagina.teclear("g")
    pagina.esperar_texto("Antes.tubos: hay cambios sin guardar")
    pagina.pulsar("Nuevo proyecto…")
    pagina.esperar_texto("Hay cambios sin guardar")
    pagina.pulsar("Cancelar", dentro="dialog")
    pagina.pulsar("Terminar de grabar")
    pagina.esperar_texto("2 notas.")


def test_medir_el_retraso_al_tocar(aplicacion):
    app, pagina = aplicacion, aplicacion.pagina
    app.abrir()
    escribir_tempo(pagina, "120")
    esperar_piano_roll(pagina)
    pagina.evaluar("document.querySelectorAll('.ayuda').forEach((e) => (e.open = true))")
    pagina.pulsar("Medir el retraso")
    empieza = time.monotonic()
    pagina.esperar_texto("Pulsa la barra espaciadora con cada clic")
    if carpeta := os.environ.get("TUBOS_CAPTURAS"):
        _capturar(pagina, Path(carpeta) / "retraso.png")
    # Quien toca, pulsa unos 150 ms después de cada clic.
    for i in range(16):
        time.sleep(max(0, empieza + 0.05 + 0.15 + i * 0.75 - time.monotonic()))
        pagina.teclear(" ")
    pagina.esperar_texto("Medido y puesto.")
    retraso = pagina.evaluar("document.querySelector('[aria-describedby=ayuda-retraso]').value")
    print(f"Pulsando unos 150 ms tarde, mide {retraso} ms")
    assert 90 <= int(retraso) <= 230


def _esperar_notas(listas, esperadas):
    fin = time.monotonic() + 10
    while listas[-1] != esperadas:
        assert time.monotonic() < fin, listas[-1]
        time.sleep(0.02)


def _capturar_si_se_pide(pagina, nombre):
    if carpeta := os.environ.get("TUBOS_CAPTURAS"):
        _capturar(pagina, Path(carpeta) / nombre)


def _importar_midi(app, ruta):
    app.midis.append(ruta)
    app.pagina.pulsar("Importar MIDI…")


@pytest.mark.parametrize(
    ("compas", "tempo", "semitonos"), [("3/4", "97,3", 2), ("6/8", "71,37", 0), ("4/4", "120", -5)]
)
def test_exportar_e_importar_midi_devuelve_las_mismas_notas(
    aplicacion, monkeypatch, compas, tempo, semitonos
):
    app, pagina = aplicacion, aplicacion.pagina
    listas = _espiar_notas(monkeypatch)
    app.abrir()
    pagina.pulsar(compas)
    escribir_tempo(pagina, tempo)
    # El compás 1, a los dos segundos: queda sitio para la anacrusa.
    pagina.evaluar("document.querySelector('.marco').focus()")
    pagina.teclear("Home")
    pagina.teclear("ArrowRight", 200)
    pagina.pulsar("El compás 1 empieza aquí")
    esperar_piano_roll(pagina)
    if semitonos:
        app.transportar(semitonos)
    assert not pagina.esta("Exportar MIDI…")
    pagina.evaluar("document.querySelector('.piano-roll').focus()")
    pagina.teclear("ArrowLeft", 2)
    for i in range(6):
        pagina.teclear("Enter")
        pagina.esperar_texto(f"{i + 1} nota")
        # Suelta la nota, y el recuadro avanza.
        pagina.teclear("Escape")
        pagina.teclear("ArrowRight")
        pagina.teclear("ArrowUp" if i % 2 else "ArrowDown", 2)
    escritas = listas[-1]
    assert escritas[0][0] < 0 < escritas[-1][0]

    ruta = app.carpeta / "Mis notas.mid"
    app.destinos.append(ruta)
    pagina.pulsar("Exportar MIDI…")
    pagina.esperar_texto("Exportadas 6 notas")
    assert app.propuestos[-1] == "Canción de prueba.mid"
    assert "el archivo empieza un compás antes." in pagina.texto()
    _capturar_si_se_pide(pagina, f"midi-exportado-{compas.replace('/', '-')}.png")

    app.abrir(app.carpeta / "Canción de prueba.wav")
    pagina.pulsar(compas)
    escribir_tempo(pagina, tempo)
    pagina.evaluar("document.querySelector('.marco').focus()")
    pagina.teclear("Home")
    pagina.teclear("ArrowRight", 200)
    pagina.pulsar("El compás 1 empieza aquí")
    esperar_piano_roll(pagina)
    if semitonos:
        app.transportar(semitonos)
    _importar_midi(app, ruta)
    pagina.esperar_texto("Se importan 6 notas.")
    pagina.pulsar("Importar")
    pagina.esperar_texto("Importadas 6 notas")
    _esperar_notas(listas, escritas)


def _crear_grupo(ruta):
    """Varias pistas, con todo lo que no se puede importar tal cual."""

    def nota(altura, espera=0, canal=0, dura=480):
        return [
            Message("note_on", note=altura, channel=canal, time=espera),
            Message("note_on", note=altura, channel=canal, velocity=0, time=dura),
        ]

    voz = [m for i in range(20) for m in nota(60 + i % 13)]
    voz += [*nota(5), *nota(64, 480 * 1000), Message("note_on", note=62)]
    bajo = [m for i in range(4) for m in nota(40, canal=1) + nota(36, canal=9)]
    bajo += nota(43, canal=2)
    direccion = [
        MetaMessage("time_signature", numerator=3, denominator=4),
        MetaMessage("set_tempo", tempo=400_000),
        MetaMessage("set_tempo", tempo=450_000, time=960),
    ]
    MidiFile(
        tracks=[
            MidiTrack(direccion),
            MidiTrack([MetaMessage("track_name", name="Batería"), *nota(36, canal=9)]),
            MidiTrack([MetaMessage("track_name", name="Voz"), *voz]),
            MidiTrack([MetaMessage("track_name", name="Bajo y percusión"), *bajo]),
        ]
    ).save(ruta)
    return ruta


def test_importar_midi_eligiendo_la_pista(aplicacion, monkeypatch):
    app, pagina = aplicacion, aplicacion.pagina
    listas = _espiar_notas(monkeypatch)
    app.abrir()
    escribir_tempo(pagina, "120")
    esperar_piano_roll(pagina)
    pulsar_nota(pagina, 0.1, 60)
    pulsar_nota(pagina, 5.1, 72)
    pagina.esperar_texto("2 notas.")
    antes = listas[-1]
    ruta = _crear_grupo(app.carpeta / "Grupo.mid")

    # Cerrar sin elegir no cambia nada, ni en el diálogo de Windows ni en el propio.
    _importar_midi(app, None)
    pagina.esperar(f"({_ACTIVO})('Importar MIDI…')")
    _importar_midi(app, ruta)
    pagina.esperar_texto("Se importan 20 notas.")
    texto = pagina.texto()
    for frase in (
        "solo percusión",
        "23 notas, de Fa-1 a Do5",
        "canal 2, 4 notas, Mi2",
        "2 notas empiezan fuera de la canción",
        "1 nota es más grave o más aguda",
        "1 nota no tiene final",
        "El archivo tiene 2 tempos distintos",
        "El archivo está en 3/4 y tu canción, en 4/4",
        "Ya hay 2 notas.",
    ):
        assert frase in texto, frase
    _capturar_si_se_pide(pagina, "midi-elegir.png")
    # Los botones se ven sin desplazarse, aunque la ventana sea baja.
    assert pagina.evaluar("""(() => {
      const { bottom } = document.querySelector("dialog .botones").getBoundingClientRect();
      const { scrollHeight, clientHeight } = document.querySelector("dialog");
      return bottom < innerHeight && scrollHeight <= clientHeight;
    })()""")
    pagina.teclear("Escape")
    pagina.esperar("!document.querySelector('dialog[open]')")
    assert listas[-1] == antes

    # Añadir conserva las que hay. Solo se pisa la que coincide.
    _importar_midi(app, ruta)
    pagina.esperar_texto("Se importan 20 notas.")
    pagina.pulsar("Añadir")
    pagina.esperar_texto("Importadas 20 notas")
    pagina.esperar_texto("1 nota sustituye a otra que ya había")
    pagina.esperar_texto("21 notas.")
    _capturar_si_se_pide(pagina, "midi-importado.png")
    pagina.evaluar("document.querySelector('.piano-roll').scrollIntoView({ block: 'center' })")
    _capturar_si_se_pide(pagina, "midi-piano-roll.png")
    pagina.pulsar("Deshacer")
    _esperar_notas(listas, antes)
    assert "Importadas 20 notas" not in pagina.texto()

    # Otra pista, con el teclado, y en el sitio de las que hay.
    _importar_midi(app, ruta)
    pagina.esperar_texto("Se importan 20 notas.")
    pagina.teclear("ArrowDown")
    pagina.esperar_texto("4 golpes de percusión no se importan.")
    pagina.pulsar("Sustituir")
    pagina.esperar_texto("Importadas 5 notas")
    esperadas = [(960 * i, 40, 480) for i in range(4)] + [(3840, 43, 480)]
    _esperar_notas(listas, esperadas)
    pagina.pulsar("Deshacer")
    _esperar_notas(listas, antes)


def test_un_midi_danado_se_explica_y_no_cambia_nada(aplicacion, monkeypatch):
    app, pagina = aplicacion, aplicacion.pagina
    listas = _espiar_notas(monkeypatch)
    app.abrir()
    escribir_tempo(pagina, "120")
    esperar_piano_roll(pagina)
    pulsar_nota(pagina, 0.1, 60)
    pagina.esperar_texto("1 nota.")
    antes = listas[-1]
    ruta = _crear_grupo(app.carpeta / "Entero.mid")
    cortado = app.carpeta / "Cortado.mid"
    cortado.write_bytes(ruta.read_bytes()[:-30])
    _importar_midi(app, cortado)
    pagina.esperar_texto("«Cortado.mid» está dañado o incompleto.")
    pagina.evaluar("document.querySelector('.aviso').scrollIntoView({ block: 'center' })")
    _capturar_si_se_pide(pagina, "midi-danado.png")
    _importar_midi(app, app.carpeta / "Canción de prueba.wav")
    pagina.esperar_texto("«Canción de prueba.wav» no es un archivo MIDI.")
    assert "dañado" not in pagina.texto()
    assert "1 nota." in pagina.texto()
    assert listas[-1] == antes

    # Si falla el guardado, el archivo anterior sigue entero.
    destino = app.carpeta / "anterior.mid"
    destino.write_bytes(b"lo que habia")

    def fallar(ruta, *opciones, original=Path.open):
        if ruta.suffix == ".parcial":
            raise OSError(28, "No queda espacio")
        return original(ruta, *opciones)

    with monkeypatch.context() as cambios:
        cambios.setattr(Path, "open", fallar)
        app.destinos.append(destino)
        pagina.pulsar("Exportar MIDI…")
        pagina.esperar_texto("No se ha podido guardar el archivo MIDI.")
    assert destino.read_bytes() == b"lo que habia"
    assert not list(app.carpeta.glob("*.parcial"))


def test_importar_todas_las_notas_que_se_admiten_no_bloquea(aplicacion):
    app, pagina = aplicacion, aplicacion.pagina
    app.abrir(app.crear_cancion(segundos=30))
    escribir_tempo(pagina, "300")
    esperar_piano_roll(pagina)
    muchas = [
        Message(clase, note=48 + i % 30, time=12 if clase == "note_off" else 0)
        for i in range(5000)
        for clase in ("note_on", "note_off")
    ]
    ruta = app.carpeta / "Muchas.mid"
    MidiFile(tracks=[MidiTrack(muchas)]).save(ruta)
    _importar_midi(app, ruta)
    pagina.esperar_texto("Se importan 5000 notas.")
    # Lo más que pasa entre dos fotogramas desde que se pulsa hasta que está todo.
    pagina.evaluar("""(() => {
      let antes = performance.now();
      window.parada = 0;
      const mirar = (ahora) => {
        window.parada = Math.max(window.parada, ahora - antes);
        antes = ahora;
        requestAnimationFrame(mirar);
      };
      requestAnimationFrame(mirar);
    })()""")
    pagina.pulsar("Importar")
    pagina.esperar_texto("Importadas 5000 notas")
    time.sleep(1)
    parada = pagina.evaluar("window.parada")
    print(f"Con 5000 notas, la pantalla se para {parada:.0f} ms como mucho")
    assert parada < 1000


def _capturar(pagina, destino):
    imagen = pagina.pedir("Page.captureScreenshot")["data"]
    destino.write_bytes(base64.b64decode(imagen))


def _escribir_melodia(app):
    """Una canción transportada, con ritmo, dos notas, otro fondo y una imagen con su velo."""
    pagina = app.pagina
    app.abrir()
    app.transportar(2)
    escribir_tempo(pagina, "97,3")
    esperar_piano_roll(pagina)
    pagina.evaluar("document.querySelector('.piano-roll').focus()")
    for i in range(2):
        pagina.teclear("Enter")
        pagina.esperar_texto(f"{i + 1} nota")
        pagina.teclear("ArrowRight", 2)
    pagina.pulsar("Blanco")
    _poner_imagen(app)
    pagina.pulsar("Aclarar la imagen")
    pagina.esperar_texto("50 %")
    pagina.esperar_texto("hay cambios sin guardar")


_DIBUJO = "document.querySelector('.reproductor canvas').toDataURL()"


def _dibujo(pagina):
    """La vista previa con bloques cayendo, cuando ha dejado de cambiar."""
    situar(pagina, 0.5)
    anterior = None
    fin = time.monotonic() + 30
    while (actual := pagina.evaluar(_DIBUJO)) != anterior:
        assert time.monotonic() < fin
        anterior = actual
        time.sleep(0.3)
    return actual


def test_un_proyecto_se_guarda_y_se_abre_igual(aplicacion):
    app, pagina = aplicacion, aplicacion.pagina
    _escribir_melodia(app)
    antes = _dibujo(pagina)
    ruta = app.carpeta / "Mi melodía.tubos"
    app.destinos.append(ruta)
    pagina.teclear("s", con=CONTROL)
    pagina.esperar_texto("Mi melodía.tubos: guardado")
    assert app.propuestos[-1] == "Canción de prueba.tubos"

    cargar(pagina, app.direccion)
    pagina.esperar_texto("pulsa «Nuevo proyecto»")
    assert "Mi melodía" not in pagina.texto()
    assert "2 notas" not in pagina.texto()
    # El proyecto lleva la imagen dentro.
    (app.carpeta / "detalle.jpg").unlink()

    app.proyectos.append(ruta)
    pagina.pulsar("Abrir proyecto…")
    pagina.esperar_texto("Mi melodía.tubos: guardado", 60)
    pagina.esperar_texto("2 notas.")
    assert "Transportada (+2" in pagina.texto()
    assert "detalle.jpg" in pagina.texto()
    assert "50 %" in pagina.texto()
    assert _dibujo(pagina) == antes

    # Con cambios, pregunta. Cancelar no quita nada y guardar los conserva.
    pagina.pulsar("Oscuro")
    pagina.esperar_texto("hay cambios sin guardar")
    pagina.pulsar("Nuevo proyecto…")
    pagina.pulsar("Cancelar", dentro="dialog")
    assert "2 notas." in pagina.texto()
    pagina.pulsar("Nuevo proyecto…")
    pagina.teclear("Escape")
    pagina.esperar("!document.querySelector('dialog[open]')")
    antes = _dibujo(pagina)
    pagina.pulsar("Nuevo proyecto…")
    if carpeta := os.environ.get("TUBOS_CAPTURAS"):
        _capturar(pagina, Path(carpeta) / "pregunta.png")
    pagina.pulsar("Guardar y seguir")
    pagina.esperar_texto("Elegir canción…")
    pagina.pulsar("Cancelar", dentro="dialog")
    cargar(pagina, app.direccion)
    app.proyectos.append(ruta)
    pagina.pulsar("Abrir proyecto…")
    pagina.esperar_texto("Mi melodía.tubos: guardado", 60)
    assert _dibujo(pagina) == antes

    # Uno que no vale se explica, y sigue abierto lo que había.
    malo = app.carpeta / "malo.tubos"
    malo.write_bytes(b"no es un proyecto")
    app.proyectos.append(malo)
    pagina.pulsar("Abrir proyecto…")
    pagina.esperar_texto("«malo.tubos» no es un proyecto")
    assert "Mi melodía.tubos: guardado" in pagina.texto()


def test_si_se_cierra_mal_se_recupera_lo_hecho(aplicacion, tmp_path):
    app, pagina = aplicacion, aplicacion.pagina
    _escribir_melodia(app)
    antes = _dibujo(pagina)
    copias = app.temporales / "copias"
    ultimo = time.monotonic()
    fin = ultimo + 30
    while not list(copias.glob("copia-*/copia.json")):
        assert time.monotonic() < fin, "No se ha hecho la copia"
        time.sleep(0.05)
    print(f"La copia está hecha a los {time.monotonic() - ultimo:.1f} s del último cambio")
    # Al terminar el proceso, el sistema suelta la copia.
    app.puente._proyectos.cerrar()

    otra = tmp_path / "otra sesión"
    with servir_aplicacion(otra, lambda _: None, app.preguntar_destino, copias=copias) as (
        direccion,
        _,
    ):
        cargar(pagina, direccion)
        pagina.esperar_texto("se cerró con cambios sin guardar")
        if carpeta := os.environ.get("TUBOS_CAPTURAS"):
            _capturar(pagina, Path(carpeta) / "recuperar.png")
        pagina.pulsar("Recuperar")
        pagina.esperar_texto("Proyecto nuevo: hay cambios sin guardar", 60)
        pagina.esperar_texto("2 notas.")
        pagina.esperar_texto("detalle.jpg")
        assert _dibujo(pagina) == antes
        pagina.esperar("!document.querySelector('.recuperacion')")
        ruta = app.carpeta / "Recuperada.tubos"
        app.destinos.append(ruta)
        pagina.pulsar("Guardar…")
        pagina.esperar_texto("Recuperada.tubos: guardado")
        fin = time.monotonic() + 10
        while list(copias.iterdir()):
            assert time.monotonic() < fin, "Al guardar no se borran las copias"
            time.sleep(0.05)
        pagina.pedir("Page.navigate", url="about:blank")


def _poner_imagen(app, nombre="detalle"):
    ruta = app.carpeta / f"{nombre}.jpg"
    crear_imagen(nombre).save(ruta, quality=92)
    app.imagenes.append(ruta)
    pagina = app.pagina
    puesta = pagina.evaluar("document.querySelector('.imagen .nombre') !== null")
    pagina.pulsar("Cambiar imagen…" if puesta else "Elegir imagen…")
    pagina.esperar_texto(ruta.name)
    pagina.esperar("!document.querySelector('.imagen progress')")
    return ruta


def _abrir_demostracion(app):
    app.pagina.pulsar("Abrir la demostración")
    app.no_guardar()
    app.pagina.esperar_texto("Himno de la alegría")
    app.pagina.esperar("document.querySelector('.reproductor canvas')?.width > 300")


def test_la_imagen_de_fondo_se_elige_se_cambia_se_ajusta_y_se_quita(aplicacion, monkeypatch):
    app, pagina = aplicacion, aplicacion.pagina
    _abrir_demostracion(app)
    sin_imagen = _dibujo(pagina)
    _poner_imagen(app)
    con_imagen = _dibujo(pagina)
    assert con_imagen != sin_imagen
    pagina.evaluar("document.querySelector('.imagen').scrollIntoView({ block: 'center' })")
    _capturar_si_se_pide(pagina, "imagen.png")

    # Cerrar el diálogo o elegir algo que no vale no cambia nada.
    app.imagenes.append(None)
    pagina.pulsar("Cambiar imagen…")
    pagina.esperar(f"({_ACTIVO})('Cambiar imagen…')")
    foto = (app.carpeta / "detalle.jpg").read_bytes()
    falsa, cortada, enorme = (app.carpeta / f"{n}.png" for n in ("falsa", "cortada", "enorme"))
    falsa.write_bytes(b"esto no es una imagen" * 100)
    cortada.write_bytes(foto[: len(foto) // 2])
    Image.new("1", (10_000, 7_000)).save(enorme)
    for ruta, texto in ((falsa, "no es una imagen"), (cortada, "dañad"), (enorme, "demasiado")):
        app.imagenes.append(ruta)
        pagina.pulsar("Cambiar imagen…")
        pagina.esperar(f"document.querySelector('.imagen .aviso')?.innerText.includes('{texto}')")
        aviso = pagina.evaluar("document.querySelector('.imagen .aviso').innerText")
        print(aviso)
        assert ruta.name in aviso
        _capturar_si_se_pide(pagina, f"imagen-{ruta.stem}.png")
    assert "detalle.jpg" in pagina.texto()
    assert _dibujo(pagina) == con_imagen

    # El ajuste se ve, y al cambiar de imagen se conserva.
    pagina.pulsar("Oscurecer la imagen")
    pagina.esperar_texto("50 %")
    assert _dibujo(pagina) != con_imagen
    _poner_imagen(app, "clara")
    assert "50 %" in pagina.texto()
    assert "No es" not in pagina.texto()
    pagina.pulsar("Blanco")
    assert pagina.esta("Aclarar la imagen")
    pagina.pulsar("Oscuro")

    # Se puede cancelar mientras se prepara.
    _frenar(monkeypatch, almacen, "preparar_imagen")
    app.imagenes.append(app.carpeta / "detalle.jpg")
    pagina.pulsar("Cambiar imagen…")
    pagina.pulsar("Cancelar", dentro=".imagen")
    pagina.esperar(f"({_ACTIVO})('Cambiar imagen…')")
    assert "clara.jpg" in pagina.texto()
    monkeypatch.undo()

    pagina.pulsar("Quitar imagen")
    pagina.esperar("!document.querySelector('.imagen .nombre')")
    assert _dibujo(pagina) == sin_imagen

    # Es de su canción: con otra no se queda.
    _poner_imagen(app)
    _abrir_demostracion(app)
    pagina.esperar("!document.querySelector('.imagen .nombre')")
    assert _dibujo(pagina) == sin_imagen


# La primera tiene grano en cada píxel, que es lo que peor se comprime.
@pytest.mark.parametrize(
    ("fondo", "imagen", "maxima"), [("Oscuro", "detalle", 5), ("Blanco", "oscura", 3)]
)
@pytest.mark.parametrize("via", ["webcodecs", "ffmpeg"])
def test_el_video_lleva_la_misma_imagen_que_la_vista_previa(aplicacion, via, fondo, imagen, maxima):
    app, pagina = aplicacion, aplicacion.pagina
    if via == "ffmpeg":
        cargar(pagina, app.direccion, SIN_WEBCODECS)
    _abrir_demostracion(app)
    pagina.pulsar(fondo)
    _poner_imagen(app, imagen)
    # Con los mismos píxeles que el vídeo se pueden comparar uno a uno.
    lienzo = "document.querySelector('.reproductor canvas')"
    pagina.evaluar(f"{lienzo}.style = 'width: 1280px; max-width: none; height: 720px'")
    pagina.esperar(f"{lienzo}.width === 1280 && {lienzo}.height === 720")
    vista = {}
    for segundo in (0.5, 6.1, 30):
        pagina.evaluar(f"""(() => {{
          const barra = document.querySelector(".reproductor input[type=range]");
          Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")
            .set.call(barra, "{segundo}");
          barra.dispatchEvent(new Event("input", {{ bubbles: true }}));
        }})()""")
        pagina.esperar(
            f"document.querySelector('.reproductor input[type=range]').value === '{segundo}'"
        )
        datos = base64.b64decode(pagina.evaluar(_DIBUJO).split(",")[1])
        vista[segundo] = np.asarray(Image.open(io.BytesIO(datos)).convert("RGB"), int)
    pagina.evaluar(f"{lienzo}.style = ''")

    _preparar_exportacion(pagina)
    destino = app.carpeta / "Con imagen.mp4"
    app.destinos.append(destino)
    pagina.pulsar("Exportar vídeo…")
    pagina.esperar_texto("de 1213")
    # Lo que se exporta es lo que había al empezar.
    pagina.pulsar("Quitar imagen")
    pagina.esperar("!document.querySelector('.imagen .nombre')")
    pagina.esperar_texto(destino.name, 180)
    for segundo, esperado in vista.items():
        fotograma = leer_fotograma(destino, segundo + 2)
        assert fotograma.shape == esperado.shape == (720, 1280, 3)
        resta = fotograma.astype(int) - esperado
        diferencia = np.abs(resta)
        sesgo = np.abs(resta.mean(axis=(0, 1))).max()
        print(
            f"{via}, {fondo}, {imagen}, {segundo} s: sesgo {sesgo:.2f}, "
            f"media {diferencia.mean():.2f} de 255, "
            f"99 % por debajo de {np.percentile(diferencia, 99):.0f}"
        )
        if carpeta := os.environ.get("TUBOS_CAPTURAS"):
            juntos = np.vstack([esperado.astype(np.uint8), fotograma])
            Image.fromarray(juntos).save(Path(carpeta) / f"comparar-{via}-{fondo}-{segundo}.png")
        # Ni más clara ni más oscura, ni de otro color; lo demás se pierde al comprimir.
        assert sesgo < 1.5
        assert diferencia.mean() < maxima


def test_el_video_de_una_cancion_propia_de_principio_a_fin(aplicacion, buscar_el_ritmo):
    """Canción, ritmo, notas, tono, imagen, guardar, cerrar, volver a abrir y exportar."""
    app, pagina = aplicacion, aplicacion.pagina
    colas = {
        "Elegir canción…": app.canciones,
        "Elegir imagen…": app.imagenes,
        "Abrir proyecto…": app.proyectos,
    }

    def elegir(boton, ruta):
        colas.get(boton, app.destinos).append(ruta)
        pagina.pulsar(boton)

    proyecto = crear_proyecto(pagina, elegir, app.carpeta)
    _capturar_si_se_pide(pagina, "principio-a-fin.png")
    # Como al abrir la aplicación otro día: de la sesión anterior solo queda el archivo.
    cargar(pagina, app.direccion)
    video = exportar_proyecto(pagina, elegir, proyecto)
    print(describir(video.medida))
    assert video.medida.fallos == []
    assert len(video.medida.desfases) == len(MELODIA) * VECES
    assert video.variedad > FONDO_MINIMO
    assert video.segundos == pytest.approx(video.previstos, abs=1 / 60 + 0.001)
