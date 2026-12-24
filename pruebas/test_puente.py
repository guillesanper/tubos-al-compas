import time

import pytest
from tubos.api.puente import Puente
from tubos.trabajos import GestorTrabajos


@pytest.fixture
def puente(tmp_path):
    gestor = GestorTrabajos(tmp_path / "temporales")
    yield Puente(gestor)
    gestor.cerrar()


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
    job_id = puente.comprobar_programas()["datos"]["job_id"]
    fin = time.monotonic() + 30
    while (trabajo := puente.consultar_trabajo(job_id)["datos"])["estado"] in (
        "pendiente",
        "en_curso",
    ):
        assert time.monotonic() < fin
        time.sleep(0.02)
    assert trabajo["error"] is None
    programas = trabajo["resultado"]["programas"]
    assert [p["nombre"] for p in programas] == ["ffmpeg", "rubberband"]
    assert all(p["version"] != "desconocida" for p in programas)
