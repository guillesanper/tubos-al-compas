import threading
import time
import wave
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pytest
from tubos.audio import transporte
from tubos.audio.almacen import AlmacenAudio
from tubos.audio.transporte import transportar_audio
from tubos.contratos import AudioImportado, VarianteTransporte
from tubos.errores import ErrorTubos
from tubos.exportacion.audio import guardar_audio
from tubos.servidor import Medios, RegistroArchivos, ServidorLocal
from tubos.trabajos import GestorTrabajos

FRECUENCIA = 48_000
SEGUNDOS = 4
TONOS = (220, 330)
VARIANTES = list(VarianteTransporte)


def _tonos(segundos=SEGUNDOS):
    """Un tono distinto en cada canal."""
    t = np.arange(round(segundos * FRECUENCIA)) / FRECUENCIA
    # Con armónicos, como una voz: al conservar el timbre, un tono puro casi desaparece en
    # cuanto cambia de altura, y lo que se mediría es el ruido que queda.
    ondas = [sum(np.sin(2 * np.pi * tono * k * t + k) / k for k in range(1, 9)) for tono in TONOS]
    return np.stack(ondas, axis=1) * 0.2


def _escribir(ruta, onda):
    with wave.open(str(ruta), "wb") as archivo:
        archivo.setnchannels(2)
        archivo.setsampwidth(2)
        archivo.setframerate(FRECUENCIA)
        archivo.writeframes(np.round(onda * 32767).astype("<i2").tobytes())


def _leer(ruta):
    with wave.open(str(ruta), "rb") as archivo:
        assert archivo.getframerate() == FRECUENCIA
        assert archivo.getnchannels() == 2
        assert archivo.getsampwidth() == 2
        datos = archivo.readframes(archivo.getnframes())
    return np.frombuffer(datos, "<i2").reshape(-1, 2) / 32767


def _medir_tono(onda, cerca_de):
    """Frecuencia de un tono, con mucha más precisión que la separación entre puntos."""
    # Sin el principio ni el final, donde el sonido aún se está formando.
    centro = onda[FRECUENCIA // 2 : -FRECUENCIA // 2]
    puntos = 1 << 21
    espectro = np.abs(np.fft.rfft(centro * np.hanning(len(centro)), puntos))
    # Un semitono a cada lado.
    desde, hasta = (round(cerca_de * lado * puntos / FRECUENCIA) for lado in (0.944, 1.059))
    return (desde + np.argmax(espectro[desde:hasta])) * FRECUENCIA / puntos


GOLPES = np.cumsum(np.random.default_rng(5).uniform(0.3, 0.6, 24)) - 0.2


def _golpes():
    """Golpes secos, a distancias distintas para no confundir uno con otro."""
    t = np.arange(round(0.15 * FRECUENCIA)) / FRECUENCIA
    golpe = np.exp(-40 * t) * sum(np.sin(2 * np.pi * 300 * k * t) / k for k in range(1, 9))
    onda = np.zeros(round((GOLPES[-1] + 0.4) * FRECUENCIA))
    for inicio in GOLPES:
        muestra = round(inicio * FRECUENCIA)
        onda[muestra : muestra + len(golpe)] += golpe
    return np.stack([onda, onda], axis=1) * 0.3


def _ataques(onda, golpes=GOLPES):
    """Instante en el que cada golpe llega a la mitad de su fuerza."""
    ventana = np.ones(96) / 96
    fuerza = np.sqrt(np.convolve(onda[:, 0] ** 2, ventana, "same"))
    ataques = []
    for inicio in golpes:
        desde = round((inicio - 0.05) * FRECUENCIA)
        trozo = fuerza[desde : desde + round(0.15 * FRECUENCIA)]
        ataques.append((desde + np.argmax(trozo > trozo.max() / 2)) / FRECUENCIA)
    return np.array(ataques)


class Banco:
    """Lo que la aplicación tiene abierto, con una canción de prueba ya importada."""

    def __init__(self, carpeta, limite=10**9):
        self.temporales = carpeta / "Música de José, Ольга y 音楽"
        archivos = RegistroArchivos()
        self.medios = Medios(self.temporales / "medios", archivos, ServidorLocal(archivos))
        self.almacen = AlmacenAudio(self.medios, limite)
        self.gestor = GestorTrabajos(self.temporales)
        self._carpeta = carpeta

    def importar(self, sha256="a", segundos=SEGUNDOS, onda=None):
        onda = _tonos(segundos) if onda is None else onda
        segundos = len(onda) / FRECUENCIA
        _escribir(self._carpeta / "tono.wav", onda)
        direccion = self.medios.publicar(self._carpeta / "tono.wav")
        self.almacen.guardar_cancion(
            AudioImportado(nombre="tono", audio=direccion, duracion=segundos, sha256=sha256)
        )
        return direccion

    def iniciar(self, audio, semitonos, variante, preparar=lambda contexto: None, velocidad=100):
        def transportar(contexto):
            preparar(contexto)
            return transportar_audio(contexto, self.almacen, audio, semitonos, variante, velocidad)

        return self.gestor.iniciar("transporte", transportar)

    def terminar(self, job_id):
        fin = time.monotonic() + 60
        while (trabajo := self.gestor.consultar(job_id)).estado in ("pendiente", "en_curso"):
            assert time.monotonic() < fin
            time.sleep(0.02)
        return trabajo

    def transportar(self, audio, semitonos, variante, velocidad=100):
        trabajo = self.terminar(self.iniciar(audio, semitonos, variante, velocidad=velocidad))
        assert trabajo.error is None
        return trabajo.resultado

    def archivos(self):
        return [ruta for ruta in self.temporales.rglob("*") if ruta.is_file()]


@pytest.fixture
def banco(tmp_path):
    banco = Banco(tmp_path)
    yield banco
    banco.gestor.cerrar()


@pytest.fixture
def ejecuciones(monkeypatch):
    """Cuántas veces se ha llegado a usar Rubber Band."""
    buscadas = []

    def buscar(nombre, original=transporte.buscar_programa):
        buscadas.append(nombre)
        return original(nombre)

    monkeypatch.setattr(transporte, "buscar_programa", buscar)
    return buscadas


TODOS = [semitonos for semitonos in range(-12, 13) if semitonos]


def _transportar_a_todos(banco, audio, variante):
    """La onda que sale con cada cantidad de semitonos."""

    def uno(semitonos):
        resultado = banco.transportar(audio, semitonos, variante)
        onda = _leer(banco.medios.buscar(resultado["audio"]))
        assert resultado["duracion"] == len(onda) / FRECUENCIA
        return semitonos, onda

    with ThreadPoolExecutor(4) as varios:
        return list(varios.map(uno, TODOS))


@pytest.mark.parametrize("variante", VARIANTES)
def test_cambia_el_tono_y_nada_mas(banco, variante):
    audio = banco.importar()
    antes = banco.medios.buscar(audio).read_bytes()
    errores = []
    for semitonos, onda in _transportar_a_todos(banco, audio, variante):
        assert len(onda) == SEGUNDOS * FRECUENCIA
        for canal, tono in enumerate(TONOS):
            esperado = tono * 2 ** (semitonos / 12)
            errores.append(1200 * np.log2(_medir_tono(onda[:, canal], esperado) / esperado))
    print(f"{variante}, de -12 a +12: error máximo de {np.abs(errores).max():.3f} cents")
    assert np.abs(errores).max() < 5
    assert banco.medios.buscar(audio).read_bytes() == antes


@pytest.mark.parametrize("mudo", [0, 1])
@pytest.mark.parametrize("variante", VARIANTES)
def test_los_canales_no_se_mezclan_ni_se_cambian(banco, variante, mudo):
    onda = _tonos()
    onda[:, mudo] = 0
    audio = banco.importar(onda=onda)
    for semitonos in (-12, -5, 2, 12):
        resultado = banco.transportar(audio, semitonos, variante)
        obtenida = _leer(banco.medios.buscar(resultado["audio"]))
        assert not obtenida[:, mudo].any()
        assert np.std(obtenida[:, 1 - mudo]) > 0.05


@pytest.mark.parametrize("variante", VARIANTES)
def test_los_golpes_no_se_mueven_de_su_sitio(banco, variante):
    original = _golpes()
    desfases = {}
    for semitonos, onda in _transportar_a_todos(banco, banco.importar(onda=original), variante):
        diferencia = 1000 * (_ataques(onda) - _ataques(original))
        # La mediana de los primeros y de los últimos: un golpe suelto puede medirse mal.
        desfases[semitonos] = np.median(diferencia[:9]), np.median(diferencia[-9:])
    print(f"{variante}, desfase al principio y al final, en milisegundos:")
    print(", ".join(f"{s:+d}: {a:+.1f} y {b:+.1f}" for s, (a, b) in desfases.items()))
    for semitonos, (principio, final) in desfases.items():
        # No se acumula, y con pocos semitonos no llega a la cuarta parte de un fotograma.
        assert abs(principio - final) < 3
        if abs(semitonos) <= 2 or variante != "r2":
            assert max(abs(principio), abs(final)) < 4.2


def _al_maximo():
    """Música con el volumen tan alto como la que se vende: no baja del máximo casi nunca."""
    t = np.arange(SEGUNDOS * FRECUENCIA) / FRECUENCIA
    notas = [110, 220, 277.2, 329.6, 440]
    ondas = [[np.sin(2 * np.pi * n * k * t + n * k + c) / k for n in notas for k in range(1, 9)]
             for c in range(2)]  # fmt: skip
    onda = np.tanh(3 * np.stack([np.sum(canal, axis=0) for canal in ondas], axis=1))
    return onda / np.abs(onda).max()


@pytest.mark.parametrize("semitonos", [5, -2])
@pytest.mark.parametrize("variante", VARIANTES)
def test_una_cancion_al_maximo_de_volumen_no_se_distorsiona(banco, variante, semitonos):
    audio = banco.importar(onda=_al_maximo())
    resultado = banco.transportar(audio, semitonos, variante)
    onda = np.abs(_leer(banco.medios.buscar(resultado["audio"])))
    # Aprovecha todo el volumen, pero solo llega al tope en el pico más alto: si se
    # recorta lo que no cabe, hay muchas muestras seguidas en el tope.
    print(f"{variante} {semitonos:+d}: {np.sum(onda >= 1)} muestras en el tope de {onda.size}")
    assert onda.max() == 1
    assert np.sum(onda >= 1) <= 2


def test_el_volumen_solo_cambia_si_hace_falta(banco):
    resultado = banco.transportar(banco.importar(), 2, "r3")
    onda = _leer(banco.medios.buscar(resultado["audio"]))[FRECUENCIA:-FRECUENCIA]
    esperado = np.std(_tonos())
    assert np.std(onda) == pytest.approx(esperado, rel=0.01)


@pytest.mark.parametrize("muestras", [1, 10, 100, 1000, 30_000])
@pytest.mark.parametrize("variante", VARIANTES)
def test_un_sonido_muy_corto_tambien_se_transporta(banco, variante, muestras):
    # Empieza en su máximo, para que se oiga aunque tenga una sola muestra.
    onda = 0.5 * np.cos(2 * np.pi * 440 * np.arange(muestras) / FRECUENCIA)
    audio = banco.importar(onda=np.stack([onda, onda], axis=1))
    for semitonos in (-12, 2):
        resultado = banco.transportar(audio, semitonos, variante)
        obtenida = _leer(banco.medios.buscar(resultado["audio"]))
        assert len(obtenida) == muestras
        assert np.abs(obtenida).max() > 0.02


def test_la_segunda_vez_sale_de_la_cache(banco, ejecuciones):
    primero = banco.transportar(banco.importar(), 2, "r2")
    # Aunque se vuelva a importar: cuenta el contenido del original.
    segundo = banco.transportar(banco.importar(), 2, "r2")
    assert segundo == primero
    assert len(ejecuciones) == 1
    otra = banco.importar(sha256="b")
    assert banco.transportar(otra, 2, "r2")["audio"] != primero["audio"]
    assert len(ejecuciones) == 2


def test_cero_semitonos_es_la_cancion_original(banco, ejecuciones):
    audio = banco.importar()
    assert banco.transportar(audio, 0, "r3")["audio"] == audio
    assert ejecuciones == []


def test_dos_peticiones_iguales_a_la_vez_solo_se_calculan_una_vez(banco, ejecuciones):
    audio = banco.importar()
    juntas = threading.Barrier(2, timeout=10)
    trabajos = [banco.iniciar(audio, 1, "r2", lambda _: juntas.wait()) for _ in range(2)]
    uno, otro = (banco.terminar(job_id) for job_id in trabajos)
    assert uno.error is None
    assert uno.resultado == otro.resultado
    assert len(ejecuciones) == 1


def test_si_se_cancela_la_primera_sigue_la_segunda(banco, ejecuciones):
    audio = banco.importar(segundos=60)
    primera = banco.iniciar(audio, 1, "r3")
    while banco.gestor.consultar(primera).progreso < 0.05:
        time.sleep(0.02)
    segunda, tercera = (banco.iniciar(audio, 1, "r3") for _ in range(2))
    # La que espera se cancela al momento, sin que termine la que calcula.
    banco.gestor.cancelar(tercera)
    assert banco.terminar(tercera).estado == "cancelado"
    assert banco.gestor.consultar(primera).estado == "en_curso"
    banco.gestor.cancelar(primera)
    assert banco.terminar(primera).estado == "cancelado"
    assert banco.terminar(segunda).error is None
    assert len(ejecuciones) == 2


def test_muchas_peticiones_a_la_vez_no_pierden_ni_dejan_archivos(tmp_path):
    # Caben cuatro archivos, y hay hasta doce.
    banco = Banco(tmp_path, limite=1_600_000)
    try:
        canciones = [banco.importar(sha256=letra, segundos=2) for letra in "ab"]
        azar = np.random.default_rng(7)
        pedidos = [
            banco.iniciar(canciones[azar.integers(2)], int(azar.integers(1, 6)), "r2")
            for _ in range(40)
        ]
        for pedido in pedidos:
            error = banco.terminar(pedido).error
            # Una canción se puede haber borrado para hacer sitio, y entonces se dice.
            assert error is None or error.codigo == "audio_no_disponible"
        banco.importar(sha256="c", segundos=2)
        quedan = {guardado.ruta for guardado in banco.almacen._guardados.values()}
        assert set(banco.archivos()) == quedan
        assert sum(ruta.stat().st_size for ruta in quedan) <= 1_600_000
    finally:
        banco.gestor.cerrar()


def test_la_carpeta_sin_permiso_da_una_solucion(banco):
    audio = banco.importar()
    banco.gestor._temporales = banco.medios.buscar(audio)
    trabajo = banco.terminar(banco.iniciar(audio, 2, "r2"))
    assert trabajo.error.codigo == "temporales_sin_acceso"


@pytest.mark.parametrize("dano", ["cambiado", "a medias", "borrado"])
def test_un_resultado_danado_se_vuelve_a_crear(banco, ejecuciones, dano):
    audio = banco.importar()
    primero = banco.transportar(audio, 2, "r2")
    ruta = banco.medios.buscar(primero["audio"])
    bueno = ruta.read_bytes()
    if dano == "borrado":
        ruta.unlink()
    else:
        ruta.write_bytes(bueno[:-1000] + (bytes(1000) if dano == "cambiado" else b""))
    segundo = banco.transportar(audio, 2, "r2")
    assert len(ejecuciones) == 2
    assert banco.medios.buscar(segundo["audio"]).read_bytes() == bueno
    assert not ruta.exists()


@pytest.mark.parametrize("parte", [0, 30, 99])
def test_un_resultado_a_medias_no_se_guarda(banco, parte):
    """Con el disco lleno, Rubber Band acaba sin error."""
    audio = banco.importar()

    def escribir_a_medias(contexto):
        ejecutar = contexto.ejecutar

        def ejecutar_y_cortar(*argumentos, **opciones):
            ejecutar(*argumentos, **opciones)
            salida = contexto.carpeta / "salida.wav"
            contenido = salida.read_bytes()
            salida.write_bytes(contenido[: len(contenido) * parte // 100])

        contexto.ejecutar = ejecutar_y_cortar

    trabajo = banco.terminar(banco.iniciar(audio, 2, "r2", escribir_a_medias))
    assert trabajo.error.codigo == "transporte_incompleto"
    assert banco.archivos() == [banco.medios.buscar(audio)]


def test_cancelar_no_deja_restos(banco):
    audio = banco.importar(segundos=60)
    parciales = []

    def cancelar_a_medias(contexto):
        avanzar = contexto.avanzar

        def con_cancelacion(progreso, mensaje):
            if progreso > 0.1:
                parciales.extend(contexto.carpeta.iterdir())
                contexto._cancelado.set()
            avanzar(progreso, mensaje)

        contexto.avanzar = con_cancelacion

    trabajo = banco.terminar(banco.iniciar(audio, 2, "r3", cancelar_a_medias))
    assert trabajo.estado == "cancelado"
    assert parciales, "Se ha cancelado antes de que Rubber Band escribiera nada"
    assert banco.archivos() == [banco.medios.buscar(audio)]


def test_al_pasar_del_limite_se_borra_lo_mas_antiguo(tmp_path):
    # Cada archivo ocupa 768 kB: caben tres.
    banco = Banco(tmp_path, limite=2_500_000)
    try:
        audio = banco.importar()
        primero = banco.transportar(audio, 1, "r2")
        segundo = banco.transportar(audio, 2, "r2")
        assert len(banco.archivos()) == 3
        tercero = banco.transportar(audio, 3, "r2")
        assert len(banco.archivos()) == 3
        for queda in (audio, segundo["audio"], tercero["audio"]):
            assert banco.medios.buscar(queda).is_file()
        with pytest.raises(ErrorTubos):
            banco.medios.buscar(primero["audio"])
    finally:
        banco.gestor.cerrar()


def test_lo_que_se_esta_usando_no_se_borra(tmp_path):
    banco = Banco(tmp_path, limite=1)
    try:
        audio = banco.importar()
        with banco.almacen.usar(audio) as (_, ruta):
            banco.importar(sha256="b")
            assert ruta.is_file()
        banco.importar(sha256="c")
        assert not ruta.exists()
        assert len(banco.archivos()) == 1
    finally:
        banco.gestor.cerrar()


@pytest.mark.parametrize("parte", [0, 50])
def test_si_la_cancion_guardada_se_estropea_hay_un_error(banco, parte):
    audio = banco.importar()
    ruta = banco.medios.buscar(audio)
    contenido = ruta.read_bytes()
    ruta.write_bytes(contenido[: len(contenido) * parte // 100])
    trabajo = banco.terminar(banco.iniciar(audio, 2, "r2"))
    assert trabajo.error.codigo == "transporte_incompleto"
    ruta.unlink()
    trabajo = banco.terminar(banco.iniciar(audio, 2, "r2"))
    assert trabajo.error.codigo == "audio_no_disponible"


def test_no_se_transporta_un_resultado(banco):
    primero = banco.transportar(banco.importar(), 2, "r2")
    trabajo = banco.terminar(banco.iniciar(primero["audio"], 2, "r2"))
    assert trabajo.error.codigo == "audio_ya_transportado"


@pytest.mark.parametrize(
    ("semitonos", "variante", "codigo"),
    [
        (13, "r2", "semitonos_no_validos"),
        (0.5, "r2", "semitonos_no_validos"),
        (1, "r4", "variante_desconocida"),
    ],
)
def test_una_peticion_imposible_se_rechaza(puente, semitonos, variante, codigo):
    assert puente.transportar_cancion("x", semitonos, variante)["error"]["codigo"] == codigo


def test_se_transporta_por_el_puente(tmp_path, puente, elegidas, importar_por_puente):
    _escribir(tmp_path / "canción.wav", _tonos())
    elegidas.append(tmp_path / "canción.wav")

    def terminar(respuesta):
        fin = time.monotonic() + 60
        while time.monotonic() < fin:
            trabajo = puente.consultar_trabajo(respuesta["datos"]["job_id"])["datos"]
            if trabajo["estado"] not in ("pendiente", "en_curso"):
                return trabajo["resultado"]
            time.sleep(0.02)
        raise AssertionError("No ha terminado")

    cancion = terminar(importar_por_puente())["cancion"]
    resultado = terminar(puente.transportar_cancion(cancion["audio"], -2, "r3_formantes"))
    assert resultado["semitonos"] == -2
    assert puente._medios.buscar(resultado["audio"]).is_file()


def test_guarda_el_resultado_donde_elige_el_usuario(banco, tmp_path):
    carpeta = tmp_path / "Mi música"
    carpeta.mkdir()
    destino = carpeta / "Canción (+2).wav"
    destino.write_bytes(b"anterior")
    resultado = banco.transportar(banco.importar(), 2, "r2")

    def guardar(cancelar):
        def trabajo(contexto):
            if cancelar:
                contexto._cancelado.set()
            with banco.almacen.usar(resultado["audio"]) as (_, ruta):
                return guardar_audio(contexto, ruta, destino)

        return banco.terminar(banco.gestor.iniciar("guardado", trabajo))

    assert guardar(cancelar=True).estado == "cancelado"
    assert destino.read_bytes() == b"anterior"
    assert guardar(cancelar=False).resultado["ruta"] == str(destino)
    assert destino.read_bytes() == banco.medios.buscar(resultado["audio"]).read_bytes()
    assert list(carpeta.iterdir()) == [destino]


def test_el_destino_de_un_audio_no_sirve_para_un_video(puente, tmp_path):
    destino = puente.elegir_destino_audio("Canción (+2)")["datos"]["destino"]
    assert destino["ruta"] == str(tmp_path / "Canción (+2).wav")
    with pytest.raises(ErrorTubos):
        puente._destinos.retirar(destino["id"])


def test_un_nombre_largo_no_pierde_el_tono(puente):
    """Si no, dos tonos de la misma canción propondrían el mismo archivo."""
    ruta = puente.elegir_destino_audio("Una canción larga " * 10 + " (+2)")["datos"]["destino"]
    nombre = Path(ruta["ruta"]).name
    assert nombre.startswith("Una canción larga")
    assert nombre.endswith(" (+2).wav")
    assert len(nombre) <= 104


@pytest.mark.parametrize("velocidad", [75, 50])
@pytest.mark.parametrize("variante", VARIANTES)
def test_mas_despacio_conserva_el_tono_y_cada_golpe_en_su_sitio(banco, variante, velocidad):
    tonos, golpes = banco.importar(), banco.importar(sha256="golpes", onda=_golpes())

    def ralentizar(audio, semitonos):
        resultado = banco.transportar(audio, semitonos, variante, velocidad)
        onda = _leer(banco.medios.buscar(resultado["audio"]))
        assert resultado["velocidad"] == velocidad
        assert resultado["duracion"] == len(onda) / FRECUENCIA
        return onda

    errores = []
    for semitonos in (0, 3):
        onda = ralentizar(tonos, semitonos)
        assert len(onda) == SEGUNDOS * FRECUENCIA * 100 / velocidad
        for canal, tono in enumerate(TONOS):
            esperado = tono * 2 ** (semitonos / 12)
            errores.append(1200 * np.log2(_medir_tono(onda[:, canal], esperado) / esperado))
    lenta = ralentizar(golpes, 0)
    esperados = GOLPES * 100 / velocidad
    desfases = 1000 * (_ataques(lenta, esperados) - esperados)
    desfases -= np.median(1000 * (_ataques(_golpes()) - GOLPES))
    principio, final = np.median(desfases[:9]), np.median(desfases[-9:])
    print(f"{variante} al {velocidad} %: tono, {np.abs(errores).max():.3f} cents como mucho")
    print(f"  golpes, {principio:+.1f} ms al principio y {final:+.1f} ms al final")
    assert np.abs(errores).max() < 5
    assert abs(principio - final) < 3


def test_la_version_lenta_no_quita_de_la_cache_a_la_normal(tmp_path, ejecuciones):
    banco = Banco(tmp_path, limite=1)
    try:
        audio = banco.importar(segundos=2)
        normal = banco.transportar(audio, 2, "r2")
        lenta = banco.transportar(audio, 2, "r2", 50)
        assert banco.transportar(audio, 2, "r2") == normal
        assert banco.transportar(audio, 2, "r2", 50) == lenta
        assert len(ejecuciones) == 2
        assert banco.medios.buscar(audio).is_file()
    finally:
        banco.gestor.cerrar()


def test_una_velocidad_que_no_existe_se_rechaza(puente):
    respuesta = puente.ralentizar_cancion("x", 0, "r3", 30)
    assert respuesta["error"]["codigo"] == "velocidad_no_valida"
