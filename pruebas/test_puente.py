import subprocess
import time
import urllib.request

import pytest
from tubos.api.puente import Puente
from tubos.audio.demostracion import crear_audio
from tubos.exportacion.destinos import Destinos
from tubos.rutas import buscar_programa
from tubos.servidor import Medios, RegistroArchivos, ServidorLocal
from tubos.trabajos import GestorTrabajos


@pytest.fixture
def puente(tmp_path):
    archivos = RegistroArchivos()
    servidor = ServidorLocal(archivos)
    servidor.iniciar()
    gestor = GestorTrabajos(tmp_path / "temporales")
    medios = Medios(tmp_path / "temporales" / "medios", archivos, servidor)
    yield Puente(gestor, medios, Destinos(lambda carpeta, nombre: tmp_path / nombre))
    gestor.cerrar()
    servidor.detener()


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
    cancion = _esperar(puente, puente.preparar_demostracion()["datos"]["job_id"])
    assert cancion["escena"]["titulo"] == "Himno de la alegría"
    with urllib.request.urlopen(cancion["audio"], timeout=5) as respuesta:
        assert respuesta.headers["Content-Type"] == "audio/wav"
        recibido = respuesta.read()
    crear_audio(tmp_path / "esperado.wav")
    assert recibido == (tmp_path / "esperado.wav").read_bytes()


@pytest.fixture
def audio(puente):
    return _esperar(puente, puente.preparar_demostracion()["datos"]["job_id"])["audio"]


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
    # De lo temporal solo queda el audio de la canción.
    [queda] = (tmp_path / "temporales").rglob("*.*")
    assert queda.suffix == ".wav"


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
        "audio": "medio_desconocido",
        "incompleto": "video_incompleto",
    }
    if caso == "cancelado":
        # Si ha llegado tarde, FFmpeg ya ha dicho que esto no es un vídeo.
        assert final["estado"] in ("cancelado", "error")
    else:
        assert final["error"]["codigo"] == esperado[caso]
    [queda] = (tmp_path / "temporales").rglob("*.*")
    assert queda.suffix == ".wav"
    assert not (tmp_path / "Prueba.mp4").exists()
