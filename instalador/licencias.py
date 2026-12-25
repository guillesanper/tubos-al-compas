"""Reúne las licencias de todo lo que lleva el paquete.

    uv run python instalador/licencias.py carpeta

Termina con error si algún componente no tiene su texto, para que no se quede fuera uno nuevo.
"""

import argparse
import importlib.metadata as metadatos
import json
import re
import shutil
import sys
from pathlib import Path

from packaging.requirements import Requirement

RAIZ = Path(__file__).resolve().parents[1]
PROPIAS = Path(__file__).with_name("licencias")
"""Textos de lo que no los trae consigo."""
_NOMBRES = re.compile(r"(licen[cs]e|copying|notice|authors)", re.IGNORECASE)
_FUENTES = {
    "ffmpeg": "https://ffmpeg.org y, para esta compilación, https://www.gyan.dev/ffmpeg/builds",
    "rubberband": "https://breakfastquay.com/rubberband",
}
_PRESENTACION = """\
Tubos al compás es software libre, con licencia GPL-3.0. Su código fuente está en
https://github.com/guillesanper/tubos-al-compas

En esta carpeta están las licencias de los componentes que incluye:

"""


def _dependencias(paquete: str) -> set[str]:
    """Lo que instala el paquete en este sistema, sin las herramientas de desarrollo."""
    encontradas: set[str] = set()
    pendientes = [paquete]
    while pendientes:
        for texto in metadatos.requires(pendientes.pop()) or []:
            requisito = Requirement(texto)
            nombre = requisito.name.lower().replace("_", "-")
            aplica = requisito.marker is None or requisito.marker.evaluate({"extra": ""})
            if aplica and nombre not in encontradas:
                encontradas.add(nombre)
                pendientes.append(nombre)
    return encontradas


def ajenos() -> list[str]:
    """Los módulos instalados que no son de la aplicación, como los de desarrollo.

    PyInstaller recoge también lo que una biblioteca usa solo si lo encuentra. NumPy, por
    ejemplo, usa psutil en sus propias pruebas, y acabaría en el paquete sin su licencia.
    """
    propios = _dependencias("tubos-al-compas") | {"tubos-al-compas"}
    return sorted(
        modulo
        for modulo, paquetes in metadatos.packages_distributions().items()
        if not {paquete.lower().replace("_", "-") for paquete in paquetes} & propios
    )


def _copiar(archivos: list[Path], destino: Path) -> None:
    if not archivos:
        raise SystemExit(
            f"No se encuentra la licencia de {destino.name}. Añádela en {PROPIAS.relative_to(RAIZ)}"
        )
    destino.mkdir(parents=True)
    for archivo in archivos:
        libre = destino / archivo.name
        while libre.exists():
            libre = libre.with_name(f"{archivo.parent.name}-{libre.name}")
        shutil.copyfile(archivo, libre)


def _de_python(nombre: str, destino: Path) -> str:
    paquete = metadatos.distribution(nombre)
    archivos = [
        Path(paquete.locate_file(archivo))
        for archivo in paquete.files or []
        if _NOMBRES.match(archivo.name) and ".dist-info" in archivo.parts[0]
    ]
    propia = PROPIAS / f"{paquete.name}.txt"
    if not archivos and propia.is_file():
        archivos = [propia]
    _copiar(archivos, destino / paquete.name)
    return f"{paquete.name} {paquete.version}: https://pypi.org/project/{paquete.name}"


def _de_la_interfaz(destino: Path) -> list[str]:
    frontend = RAIZ / "frontend"
    bloqueo = json.loads((frontend / "package-lock.json").read_text(encoding="utf-8"))
    lineas = []
    for ruta, datos in bloqueo["packages"].items():
        nombre = ruta.removeprefix("node_modules/")
        # Los tipos no llegan a la interfaz compilada.
        solo_tipos = nombre.startswith("@types/") or nombre == "csstype"
        if not nombre or datos.get("dev") or solo_tipos:
            continue
        carpeta = frontend / ruta
        archivos = [archivo for archivo in carpeta.iterdir() if _NOMBRES.match(archivo.name)]
        _copiar(archivos, destino / nombre.replace("/", "-").removeprefix("@"))
        lineas.append(f"{nombre} {datos['version']}: https://www.npmjs.com/package/{nombre}")
    return lineas


def _de_python_mismo(destino: Path) -> str:
    base = Path(sys.base_prefix)
    version = f"{sys.version_info.major}.{sys.version_info.minor}"
    posibles = [base / "LICENSE.txt", base / "lib" / f"python{version}" / "LICENSE.txt"]
    _copiar([ruta for ruta in posibles if ruta.is_file()][:1], destino / "Python")
    # Las de Expat, zlib, libmpdec y otras partes de Python solo están en su documentación.
    shutil.copyfile(PROPIAS / "Python.txt", destino / "Python" / "bibliotecas.txt")
    return f"Python {sys.version.split()[0]}: https://www.python.org"


def _de_los_programas(destino: Path) -> list[str]:
    lineas = []
    for programa in json.loads((RAIZ / "herramientas/externas.json").read_text(encoding="utf-8")):
        nombre = programa["nombre"]
        carpeta = RAIZ / "externos" / nombre
        textos = [ruta for ruta in carpeta.glob("*") if ruta.suffix in ("", ".txt")]
        _copiar([ruta for ruta in textos if not ruta.name.startswith(".")], destino / nombre)
        lineas.append(f"{nombre} {programa['version']}: {_FUENTES[nombre]}")
    return lineas


def reunir(destino: Path, con_programas: bool = True) -> list[str]:
    if destino.exists():
        shutil.rmtree(destino)
    destino.mkdir(parents=True)
    paquetes = _dependencias("tubos-al-compas")
    lineas = [_de_python_mismo(destino)]
    # Su arranque forma parte del ejecutable.
    lineas += [_de_python(nombre, destino) for nombre in sorted(paquetes | {"pyinstaller"})]
    lineas += _de_la_interfaz(destino)
    _copiar([PROPIAS / "WebView2.txt"], destino / "WebView2")
    lineas.append("WebView2 (bibliotecas): https://www.nuget.org/packages/Microsoft.Web.WebView2")
    if con_programas:
        lineas += _de_los_programas(destino)
        shutil.copyfile(PROPIAS / "libsndfile.txt", destino / "rubberband" / "libsndfile.txt")
    shutil.copyfile(RAIZ / "LICENSE", destino / "LICENSE.txt")
    texto = _PRESENTACION + "".join(f"- {linea}\n" for linea in lineas)
    # Con esta marca, el Bloc de notas muestra bien las tildes en cualquier versión.
    (destino / "LEEME.txt").write_text(texto, encoding="utf-8-sig", newline="\r\n")
    return lineas


if __name__ == "__main__":
    opciones = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    opciones.add_argument("destino", type=Path)
    for linea in reunir(opciones.parse_args().destino):
        print(linea)
