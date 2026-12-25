"""Lo que va en el paquete tiene que llevar su licencia."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "instalador"))
import licencias


def test_lo_de_desarrollo_no_va_en_el_paquete():
    ajenos = licencias.ajenos()
    # NumPy importa psutil si está instalado, y PyInstaller lo recogía.
    assert {"psutil", "websockets", "pytest", "setuptools", "PyInstaller"} <= set(ajenos)
    assert not {"numpy", "pydantic", "pydantic_core", "webview", "bottle", "tubos"} & set(ajenos)


def test_hay_licencia_de_todo(tmp_path):
    lineas = licencias.reunir(tmp_path / "licencias", con_programas=False)
    python = (tmp_path / "licencias/Python/bibliotecas.txt").read_text("utf-8")
    assert all(f"\n{nombre}\n---" in python for nombre in ("OpenSSL", "expat", "zlib", "libmpdec"))
    for linea in lineas[1:]:
        nombre = linea.split(" ")[0].replace("/", "-").removeprefix("@")
        textos = [t for t in (tmp_path / "licencias" / nombre).iterdir() if t.stat().st_size > 200]
        assert textos, linea
