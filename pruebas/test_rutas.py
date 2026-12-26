import os
import subprocess
import sys
import tempfile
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


def test_si_no_se_puede_escribir_se_dice_donde(tmp_path):
    # Un archivo en su sitio falla igual que una carpeta sin permiso, en cualquier sistema.
    ocupada = tmp_path / "temporales"
    ocupada.write_text("")
    with pytest.raises(ErrorTubos) as fallo:
        rutas.crear_temporales_de_sesion(ocupada)
    assert fallo.value.codigo == "temporales_sin_acceso"
    assert str(ocupada) in fallo.value.mensaje


def test_lo_temporal_de_otros_programas_va_a_la_sesion(tmp_path, monkeypatch):
    for nombre in ("TEMP", "TMP", "TMPDIR"):
        monkeypatch.setenv(nombre, "otra")
    monkeypatch.setattr(tempfile, "tempdir", None)
    carpeta = tmp_path / "sesión" / "navegador"
    rutas.llevar_lo_temporal_a(carpeta)
    assert tempfile.gettempdir() == str(carpeta)
    orden = [sys.executable, "-c", "import tempfile; print(ascii(tempfile.gettempdir()))"]
    hijo = subprocess.run(orden, capture_output=True, text=True, check=True).stdout
    assert hijo.strip() == ascii(str(carpeta))


def test_un_programa_que_falta_da_una_solucion():
    with pytest.raises(ErrorTubos) as fallo:
        rutas.buscar_programa("programa-inexistente")
    assert fallo.value.codigo == "programa_no_encontrado"
    assert fallo.value.solucion


def test_al_desinstalar_se_borra_solo_lo_temporal(tmp_path, monkeypatch):
    base = tmp_path / "TubosAlCompas"
    monkeypatch.setattr(rutas, "carpeta_datos", lambda: base)
    rutas.borrar_datos()
    (base / "temporales" / "sesion-1").mkdir(parents=True)
    (base / "tubos.log").write_text("fallo", encoding="utf-8")
    trabajo = base / "trabajo del usuario"
    trabajo.write_text("importante", encoding="utf-8")
    rutas.borrar_datos()
    assert list(base.iterdir()) == [trabajo]
    trabajo.unlink()
    rutas.borrar_datos()
    assert not base.exists()


def test_el_codigo_que_identifica_la_aplicacion_no_cambia():
    """Con otro UpgradeCode, Windows no quitaría la versión anterior al actualizar."""
    instalador = (rutas.raiz() / "instalador" / "Package.wxs").read_text(encoding="utf-8")
    assert 'UpgradeCode="250470F4-9605-4190-AD7D-A0A55A413958"' in instalador
