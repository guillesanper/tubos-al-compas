import time
import urllib.request

import pytest
from tubos.api.puente import Puente
from tubos.audio.demostracion import crear_audio
from tubos.servidor import Medios, RegistroArchivos, ServidorLocal
from tubos.trabajos import GestorTrabajos


@pytest.fixture
def puente(tmp_path):
    archivos = RegistroArchivos()
    servidor = ServidorLocal(archivos)
    servidor.iniciar()
    gestor = GestorTrabajos(tmp_path / "temporales")
    yield Puente(gestor, Medios(tmp_path / "temporales" / "medios", archivos, servidor))
    gestor.cerrar()
    servidor.detener()


def _esperar(puente, job_id):
    fin = time.monotonic() + 30
    while (trabajo := puente.consultar_trabajo(job_id)["datos"])["estado"] in (
        "pendiente",
        "en_curso",
    ):
        assert time.monotonic() < fin
        time.sleep(0.02)
    assert trabajo["error"] is None
    return trabajo["resultado"]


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


def test_el_video_se_envia_al_servidor_no_al_puente(puente):
    recepcion = puente.abrir_recepcion_video()["datos"]
    assert recepcion["direccion"].endswith(recepcion["id"])
    peticion = urllib.request.Request(
        recepcion["direccion"],
        data=b"video",
        method="PUT",
        headers={"Content-Range": "bytes 0-4/*"},
    )
    with urllib.request.urlopen(peticion, timeout=5) as respuesta:
        assert respuesta.status == 204
