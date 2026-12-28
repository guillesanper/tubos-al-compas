import hashlib
import subprocess
import time
import urllib.request
import wave

import numpy as np
import pytest
from escena_larga import crear_cancion
from tubos.audio.importacion import importar_audio
from tubos.rutas import buscar_programa
from tubos.servidor import Medios, RegistroArchivos, ServidorLocal
from tubos.trabajos import GestorTrabajos

CANONICO = 48_000
SEGUNDOS = 6.0123
FORMATOS = {
    "cancion.wav": [],
    "cancion.flac": [],
    "cancion.mp3": ["-c:a", "libmp3lame", "-b:a", "256k"],
    "cancion.ogg": ["-c:a", "libvorbis", "-q:a", "8"],
}


def _onda(frecuencia, canales, segundos=SEGUNDOS):
    """Un barrido distinto en cada canal. Se puede calcular a cualquier frecuencia."""
    t = np.arange(round(segundos * frecuencia)) / frecuencia
    fases = [300 * t + 300 * t**2, 4000 * t - 250 * t**2][:canales]
    return np.stack([np.sin(2 * np.pi * fase) for fase in fases], axis=1) * 0.5


def _escribir(ruta, onda, frecuencia):
    with wave.open(str(ruta), "wb") as archivo:
        archivo.setnchannels(onda.shape[1])
        archivo.setsampwidth(2)
        archivo.setframerate(frecuencia)
        archivo.writeframes(np.round(onda * 32767).astype("<i2").tobytes())


def _leer(ruta):
    with wave.open(str(ruta), "rb") as archivo:
        assert archivo.getframerate() == CANONICO
        assert archivo.getnchannels() == 2
        assert archivo.getsampwidth() == 2
        datos = archivo.readframes(archivo.getnframes())
    return np.frombuffer(datos, "<i2").reshape(-1, 2) / 32767


def _convertir(origen, destino, *opciones):
    orden = [buscar_programa("ffmpeg"), "-v", "error", "-nostdin", "-y", "-i", origen]
    subprocess.run([*orden, *opciones, destino], check=True, timeout=60)
    return destino


def _crear(carpeta, nombre, frecuencia=44_100, canales=2, opciones=None):
    _escribir(carpeta / "fuente.wav", _onda(frecuencia, canales), frecuencia)
    destino = carpeta / nombre
    return _convertir(
        carpeta / "fuente.wav", destino, *(FORMATOS[nombre] if opciones is None else opciones)
    )


def _resumen(ruta):
    return hashlib.sha256(ruta.read_bytes()).hexdigest()


def _terminar(consultar):
    fin = time.monotonic() + 60
    while (trabajo := consultar()).estado in ("pendiente", "en_curso"):
        assert time.monotonic() < fin
        time.sleep(0.02)
    return trabajo


@pytest.fixture
def temporales(tmp_path):
    return tmp_path / "temporales"


@pytest.fixture
def medios(temporales):
    archivos = RegistroArchivos()
    return Medios(temporales / "medios", archivos, ServidorLocal(archivos))


@pytest.fixture
def importar(temporales, medios):
    """Importa como la aplicación y devuelve el trabajo terminado."""
    gestor = GestorTrabajos(temporales)

    def hacerlo(ruta, funcion=importar_audio):
        antes = _resumen(ruta)
        job_id = gestor.iniciar("importacion", lambda contexto: funcion(contexto, medios, ruta))
        trabajo = _terminar(lambda: gestor.consultar(job_id))
        assert _resumen(ruta) == antes, "El original ha cambiado"
        return trabajo

    yield hacerlo
    gestor.cerrar()


@pytest.fixture
def leer_importado(importar, medios):
    def hacerlo(ruta):
        trabajo = importar(ruta)
        assert trabajo.error is None
        assert trabajo.resultado["sha256"] == _resumen(ruta)
        onda = _leer(medios.buscar(trabajo.resultado["audio"]))
        assert trabajo.resultado["duracion"] == len(onda) / CANONICO
        return onda

    return hacerlo


def _desfase(esperada, obtenida):
    """Muestras que `obtenida` va por detrás de `esperada`, con un trozo que las contiene."""
    puntos = 1 << 17
    producto = np.fft.rfft(obtenida, puntos) * np.conj(np.fft.rfft(esperada, puntos))
    correlacion = np.fft.irfft(producto, puntos)
    mejor = int(np.argmax(correlacion))
    return mejor - puntos if mejor > puntos // 2 else mejor


def _comprobar_onda(obtenida, canales=2):
    esperada = _onda(CANONICO, canales)
    if canales == 1:
        esperada = np.repeat(esperada, 2, axis=1)
    assert abs(len(obtenida) - len(esperada)) <= 1
    obtenida = obtenida[: len(esperada)]
    esperada = esperada[: len(obtenida)]
    for canal in range(2):
        for trozo in (slice(0, CANONICO), slice(-CANONICO, None)):
            assert _desfase(esperada[trozo, canal], obtenida[trozo, canal]) == 0
        # Además de estar en su sitio, suena igual de fuerte y en su canal.
        error = np.std(obtenida[:, canal] - esperada[:, canal]) / np.std(esperada[:, canal])
        assert error < 0.05


@pytest.mark.parametrize("canales", [1, 2])
@pytest.mark.parametrize("frecuencia", [44_100, 48_000])
@pytest.mark.parametrize("nombre", FORMATOS)
def test_no_añade_ni_quita_muestras(tmp_path, leer_importado, nombre, frecuencia, canales):
    ruta = _crear(tmp_path, nombre, frecuencia, canales)
    _comprobar_onda(leer_importado(ruta), canales)


def test_un_wav_canonico_no_cambia(tmp_path, leer_importado):
    ruta = tmp_path / "igual.wav"
    _escribir(ruta, _onda(CANONICO, 2), CANONICO)
    assert np.array_equal(leer_importado(ruta), _leer(ruta))


@pytest.mark.parametrize(
    ("nombre", "opciones"),
    [
        ("opus.ogg", ["-c:a", "libopus", "-b:a", "256k"]),
        ("24 bits.flac", ["-sample_fmt", "s32"]),
        ("coma flotante.wav", ["-c:a", "pcm_f32le"]),
        ("grande.wav", ["-rf64", "always"]),
        ("variable.mp3", ["-c:a", "libmp3lame", "-q:a", "2", "-metadata", "title=Canción"]),
    ],
)
def test_otras_clases_de_los_mismos_formatos(tmp_path, leer_importado, nombre, opciones):
    _comprobar_onda(leer_importado(_crear(tmp_path, nombre, CANONICO, 2, opciones)))


def test_un_mp3_sin_etiqueta_conserva_su_relleno(tmp_path, leer_importado):
    """Sin ella no hay forma de saber dónde empieza la música: no se inventa."""
    opciones = [*FORMATOS["cancion.mp3"], "-write_xing", "0"]
    onda = leer_importado(_crear(tmp_path, "sin etiqueta.mp3", CANONICO, 2, opciones))
    esperada = _onda(CANONICO, 2)
    assert _desfase(esperada[:CANONICO, 0], onda[:CANONICO, 0]) == 1105
    assert len(esperada) + 1105 <= len(onda) < len(esperada) + 1105 + 1152


def test_un_mp3_con_caratula_y_etiquetas_al_final(tmp_path, leer_importado):
    _crear(tmp_path, "cancion.mp3")
    imagen = tmp_path / "caratula.png"
    dibujo = ["-f", "lavfi", "-i", "testsrc=s=600x600"]
    orden = [buscar_programa("ffmpeg"), "-v", "error", "-y", *dibujo, "-frames:v", "1", imagen]
    subprocess.run(orden, check=True, timeout=60)
    con_imagen = tmp_path / "caratula.mp3"
    opciones = ["-i", imagen, "-map", "0", "-map", "1", "-c", "copy", "-id3v2_version", "3"]
    _convertir(tmp_path / "cancion.mp3", con_imagen, *opciones)
    assert con_imagen.stat().st_size > (tmp_path / "cancion.mp3").stat().st_size + 1000
    con_imagen.write_bytes(con_imagen.read_bytes() + b"TAG" + bytes(125))
    _comprobar_onda(leer_importado(con_imagen))


def test_rutas_con_espacios_tildes_y_simbolos(tmp_path, importar):
    carpeta = tmp_path / "Música de 3.º (año 100%) %03d"
    carpeta.mkdir()
    ruta = _crear(tmp_path, "cancion.mp3").rename(carpeta / "-¡Qué niño! ñandú & cía.mp3")
    trabajo = importar(ruta)
    assert trabajo.error is None
    assert trabajo.resultado["nombre"] == "-¡Qué niño! ñandú & cía"


def test_manda_el_contenido_y_no_la_extension(tmp_path, leer_importado):
    _comprobar_onda(leer_importado(_crear(tmp_path, "cancion.flac").rename(tmp_path / "x.mp3")))


def _fallo(importar, temporales, ruta):
    trabajo = importar(ruta)
    assert trabajo.estado == "error"
    assert ruta.name in trabajo.error.mensaje
    assert [p for p in temporales.rglob("*") if p.is_file()] == []
    return trabajo.error.codigo


@pytest.mark.parametrize("parte", [0.02, 0.6, 0.99])
@pytest.mark.parametrize("nombre", [*FORMATOS, "sin etiqueta.mp3"])
def test_un_archivo_cortado_da_un_error(tmp_path, importar, temporales, nombre, parte):
    opciones = FORMATOS.get(nombre, [*FORMATOS["cancion.mp3"], "-write_xing", "0"])
    ruta = _crear(tmp_path, nombre, opciones=opciones)
    contenido = ruta.read_bytes()
    ruta.write_bytes(contenido[: int(len(contenido) * parte)])
    # Si no queda ni un trozo entero, es FFmpeg quien no puede con él.
    assert _fallo(importar, temporales, ruta) in ("audio_danado", "audio_no_se_puede_leer")


@pytest.mark.parametrize("dano", ["ruido", "ceros", "falta un trozo"])
@pytest.mark.parametrize(
    "nombre", ["cancion.flac", "cancion.mp3", "sin etiqueta.mp3", "cancion.ogg"]
)
def test_un_archivo_danado_por_dentro_da_un_error(tmp_path, importar, temporales, nombre, dano):
    opciones = FORMATOS.get(nombre, [*FORMATOS["cancion.mp3"], "-write_xing", "0"])
    ruta = _crear(tmp_path, nombre, opciones=opciones)
    contenido = ruta.read_bytes()
    mitad, ancho = len(contenido) // 2, 5000
    nuevo = {
        "ruido": np.random.default_rng(1).bytes(ancho),
        "ceros": bytes(ancho),
        "falta un trozo": b"",
    }[dano]
    ruta.write_bytes(contenido[:mitad] + nuevo + contenido[mitad + ancho :])
    assert _fallo(importar, temporales, ruta) == "audio_danado"


@pytest.mark.parametrize("nombre", ["cancion.flac", "cancion.ogg"])
def test_basta_un_byte_cambiado_si_el_formato_permite_verlo(tmp_path, importar, temporales, nombre):
    ruta = _crear(tmp_path, nombre)
    contenido = bytearray(ruta.read_bytes())
    contenido[len(contenido) // 2] ^= 0xFF
    ruta.write_bytes(contenido)
    assert _fallo(importar, temporales, ruta) == "audio_danado"


@pytest.mark.parametrize(
    ("contenido", "codigo"),
    [
        (b"", "audio_danado"),
        (b"Esto es un texto.\n" * 5000, "audio_no_reconocido"),
        (b"\xff\xd8\xff\xe0" + np.random.default_rng(2).bytes(200_000), "audio_no_reconocido"),
        (bytes(100_000), "audio_no_reconocido"),
        (b"ID3\x04\0\0\0\x7f\x7f\x7f" + bytes(100), "audio_danado"),
        (b"RIFF\x24\0\0\0WAVE", "audio_danado"),
        (b"fLaC\0\0\0\x22", "audio_danado"),
        (b"OggS", "audio_danado"),
    ],
)
def test_lo_que_no_es_una_cancion(tmp_path, importar, temporales, contenido, codigo):
    ruta = tmp_path / "canción falsa.mp3"
    ruta.write_bytes(contenido)
    assert _fallo(importar, temporales, ruta) == codigo


def test_un_wav_sin_ninguna_muestra(tmp_path, importar, temporales):
    ruta = tmp_path / "vacia.wav"
    _escribir(ruta, np.zeros((0, 2)), 44_100)
    assert _fallo(importar, temporales, ruta) == "audio_danado"


def test_un_archivo_largo(tmp_path, importar):
    cancion = crear_cancion(300)
    cancion.crear_audio(tmp_path / "larga.wav")
    esperada = cancion.tempo.a_segundos(cancion.tick_final)
    assert esperada >= 300
    ruta = _convertir(tmp_path / "larga.wav", tmp_path / "larga.mp3", *FORMATOS["cancion.mp3"])
    trabajo = importar(ruta)
    assert trabajo.error is None
    assert trabajo.resultado["duracion"] == pytest.approx(esperada, abs=1 / CANONICO)


@pytest.mark.parametrize("nombre", FORMATOS)
def test_cancelar_a_medias_no_deja_restos(tmp_path, importar, temporales, nombre):
    ruta = _crear(tmp_path, nombre)
    parciales = []

    def importar_y_cancelar(contexto, medios, origen):
        avanzar = contexto.avanzar

        def cancelar_al_avanzar(progreso, mensaje):
            if progreso > 0:
                parciales.extend(contexto.carpeta.iterdir())
                contexto._cancelado.set()
            avanzar(progreso, mensaje)

        contexto.avanzar = cancelar_al_avanzar
        return importar_audio(contexto, medios, origen)

    trabajo = importar(ruta, importar_y_cancelar)
    assert trabajo.estado == "cancelado"
    assert parciales, "Se ha cancelado antes de que FFmpeg escribiera nada"
    assert [p for p in temporales.rglob("*") if p.is_file()] == []


def test_se_elige_con_el_dialogo_y_llega_por_el_servidor(
    tmp_path, puente, elegidas, importar_por_puente
):
    assert puente.elegir_cancion.__signature__.parameters.keys() == {"self"}
    ruta = _crear(tmp_path, "cancion.ogg")
    elegidas.append(ruta)
    job_id = importar_por_puente()["datos"]["job_id"]
    trabajo = _terminar(lambda: puente._trabajos.consultar(job_id))
    assert trabajo.error is None
    cancion, escena = trabajo.resultado["cancion"], trabajo.resultado["escena"]
    # Ya se puede ver y exportar, aunque todavía no tenga notas ni ritmo.
    assert (escena["titulo"], escena["duracion"]) == ("cancion", cancion["duracion"])
    assert len(escena["tubos"]) == 8
    assert escena["golpes"] == escena["pulsos"] == escena["compases"] == []
    with urllib.request.urlopen(cancion["audio"], timeout=5) as respuesta:
        assert respuesta.headers["Content-Type"] == "audio/wav"
        (tmp_path / "recibido.wav").write_bytes(respuesta.read())
    _comprobar_onda(_leer(tmp_path / "recibido.wav"))


def test_cerrar_el_dialogo_no_es_un_error(puente, elegidas):
    elegidas.append(None)
    assert puente.elegir_cancion() == {"ok": True, "datos": {"cancion": None}, "error": None}


def test_un_archivo_que_ya_no_esta(tmp_path, puente, elegidas, importar_por_puente):
    elegidas.append(tmp_path / "borrada.mp3")
    job_id = importar_por_puente()["datos"]["job_id"]
    trabajo = _terminar(lambda: puente._trabajos.consultar(job_id))
    assert trabajo.error.codigo == "audio_sin_acceso"


def test_solo_se_importa_lo_que_ha_salido_del_dialogo(tmp_path, puente, elegidas):
    compas = {"numerador": 3, "denominador": 4}
    ruta = _crear(tmp_path, "cancion.ogg")
    for inventada in ("", "x", str(ruta)):
        error = puente.importar_cancion(inventada, compas)["error"]
        assert error["codigo"] == "cancion_desconocida"
    elegidas += [ruta, ruta]
    primera = puente.elegir_cancion()["datos"]["cancion"]
    assert (primera["nombre"], primera["archivo"]) == ("cancion", "cancion.ogg")
    segunda = puente.elegir_cancion()["datos"]["cancion"]
    assert puente.importar_cancion(primera["id"], compas)["error"]
    assert puente.importar_cancion(segunda["id"], {"numerador": 4, "denominador": 3})["error"]
    # Si algo falla, se puede volver a intentar con la misma.
    for _ in range(2):
        assert puente.importar_cancion(segunda["id"], compas)["ok"]
