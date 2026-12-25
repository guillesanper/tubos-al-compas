import subprocess
import time
import urllib.request
import wave

import numpy as np
import pytest
from tubos.audio.demostracion import crear_audio
from tubos.rutas import buscar_programa


def _terminar(puente, job_id):
    fin = time.monotonic() + 30
    while (trabajo := puente.consultar_trabajo(job_id)["datos"])["estado"] in (
        "pendiente",
        "en_curso",
    ):
        assert time.monotonic() < fin
        time.sleep(0.02)
    return trabajo


def _esperar(puente, job_id):
    trabajo = _terminar(puente, job_id)
    assert trabajo["error"] is None
    return trabajo["resultado"]


def _enviar(puente, contenido):
    """Hace lo mismo que la interfaz al crear un vídeo. Devuelve su identificador."""
    recepcion = puente.abrir_recepcion_video()["datos"]
    assert recepcion["direccion"].endswith(recepcion["id"])
    peticion = urllib.request.Request(
        recepcion["direccion"],
        data=contenido,
        method="PUT",
        headers={"Content-Range": f"bytes 0-{len(contenido) - 1}/*"},
    )
    with urllib.request.urlopen(peticion, timeout=5) as respuesta:
        assert respuesta.status == 204
    return recepcion["id"]


def test_estado(puente):
    respuesta = puente.estado_aplicacion()
    assert respuesta["ok"]
    assert respuesta["datos"]["version"]


def test_los_errores_no_salen_como_excepciones(puente):
    respuesta = puente.consultar_trabajo("no-existe")
    assert not respuesta["ok"]
    assert respuesta["error"]["codigo"] == "trabajo_desconocido"


def test_comprueba_los_programas_reales(puente):
    """Necesita FFmpeg y Rubber Band: los instalan preparar.ps1 o apt."""
    programas = _esperar(puente, puente.comprobar_programas()["datos"]["job_id"])["programas"]
    assert [p["nombre"] for p in programas] == ["ffmpeg", "rubberband"]
    assert all(p["version"] != "desconocida" for p in programas)


def test_la_demostracion_llega_por_el_servidor(puente, tmp_path):
    proyecto = _esperar(puente, puente.preparar_demostracion()["datos"]["job_id"])
    assert proyecto["escena"]["titulo"] == proyecto["cancion"]["nombre"]
    assert proyecto["escena"]["titulo"] == "Himno de la alegría"
    with urllib.request.urlopen(proyecto["cancion"]["audio"], timeout=5) as respuesta:
        assert respuesta.headers["Content-Type"] == "audio/wav"
        recibido = respuesta.read()
    crear_audio(tmp_path / "esperado.wav")
    # La misma muestra en los dos canales.
    (tmp_path / "recibido.wav").write_bytes(recibido)
    esperado, canonico = _leer(tmp_path / "esperado.wav"), _leer(tmp_path / "recibido.wav")
    assert canonico.shape == (len(esperado), 2)
    assert (canonico == esperado).all()


def _leer(ruta):
    with wave.open(str(ruta), "rb") as archivo:
        muestras = np.frombuffer(archivo.readframes(archivo.getnframes()), "<i2")
        return muestras.reshape(-1, archivo.getnchannels())


def test_la_demostracion_se_transporta_como_cualquier_cancion(puente, audio):
    respuesta = puente.transportar_cancion(audio, -2, "r2")
    resultado = _esperar(puente, respuesta["datos"]["job_id"])
    assert resultado["semitonos"] == -2
    assert resultado["audio"] != audio


@pytest.fixture
def audio(puente):
    return _esperar(puente, puente.preparar_demostracion()["datos"]["job_id"])["cancion"]["audio"]


# La forma de onda, el audio decodificado y el original.
CANCION_ABIERTA = [".onda", ".wav", ".wav"]


def _que_queda(tmp_path):
    return sorted(ruta.suffix for ruta in (tmp_path / "temporales").rglob("*.*"))


def test_el_video_enviado_se_guarda_donde_elige_el_usuario(puente, audio, tmp_path):
    video = tmp_path / "enviado.mp4"
    orden = [buscar_programa("ffmpeg"), "-v", "error", "-f", "lavfi", "-i", "testsrc=r=30"]
    subprocess.run([*orden, "-frames:v", "30", "-c:v", "libx264", video], check=True)
    contenido = video.read_bytes()

    destino = puente.elegir_destino("Prueba")["datos"]["destino"]
    identificador = _enviar(puente, contenido)
    respuesta = puente.unir_video(identificador, len(contenido), audio, 2, 1, destino["id"])
    guardado = _esperar(puente, respuesta["datos"]["job_id"])
    assert guardado["ruta"] == destino["ruta"] == str(tmp_path / "Prueba.mp4")
    assert guardado["tamano"] == (tmp_path / "Prueba.mp4").stat().st_size
    # De lo temporal solo quedan el audio de la canción y su forma de onda.
    assert _que_queda(tmp_path) == CANCION_ABIERTA


@pytest.mark.parametrize("caso", ["destino", "audio", "incompleto", "cancelado"])
def test_si_no_se_puede_unir_se_borra_el_video_recibido(puente, audio, tmp_path, caso):
    destino = puente.elegir_destino("Prueba")["datos"]["destino"]["id"]
    video = _enviar(puente, b"video")
    respuesta = puente.unir_video(
        video,
        6 if caso == "incompleto" else 5,
        # Una dirección del servidor que no es de una canción.
        audio.replace("medios/", "app/") if caso == "audio" else audio,
        2,
        1,
        "otro" if caso == "destino" else destino,
    )
    job_id = respuesta["datos"]["job_id"]
    if caso == "cancelado":
        puente.cancelar_trabajo(job_id)
    final = _terminar(puente, job_id)
    esperado = {
        "destino": "destino_desconocido",
        "audio": "audio_no_disponible",
        "incompleto": "video_incompleto",
    }
    if caso == "cancelado":
        # Si ha llegado tarde, FFmpeg ya ha dicho que esto no es un vídeo.
        assert final["estado"] in ("cancelado", "error")
    else:
        assert final["error"]["codigo"] == esperado[caso]
    assert _que_queda(tmp_path) == CANCION_ABIERTA
    assert not (tmp_path / "Prueba.mp4").exists()
