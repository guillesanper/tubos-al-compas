import os
import time

import pytest
from tubos import rutas
from tubos.errores import ErrorTubos


def test_borra_solo_las_sesiones_abandonadas(tmp_path):
    vieja, reciente = tmp_path / "sesion-vieja", tmp_path / "sesion-reciente"
    vieja.mkdir()
    reciente.mkdir()
    hace_un_mes = time.time() - 30 * 24 * 3600
    os.utime(vieja, (hace_un_mes, hace_un_mes))
    nueva = rutas.crear_temporales_de_sesion(tmp_path)
    assert nueva.is_dir()
    assert reciente.is_dir()
    assert not vieja.exists()


def test_un_programa_que_falta_da_una_solucion():
    with pytest.raises(ErrorTubos) as fallo:
        rutas.buscar_programa("programa-inexistente")
    assert fallo.value.codigo == "programa_no_encontrado"
    assert fallo.value.solucion
