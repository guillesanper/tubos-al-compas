"""Paquete en modo onedir. Se crea con instalador/compilar.ps1."""

import sys
from pathlib import Path

RAIZ = Path(SPECPATH).parent
sys.path[:0] = [str(RAIZ / "backend"), str(RAIZ / "instalador")]
from licencias import ajenos  # noqa: E402
from tubos import __version__  # noqa: E402

NOMBRE = "TubosAlCompas"
# FFprobe no está: solo lo usan las pruebas y las herramientas.
PROGRAMAS = {
    "ffmpeg": ["ffmpeg.exe", "LICENSE", "README.txt"],
    "rubberband": ["rubberband.exe", "sndfile.dll", "COPYING.txt", "README.txt"],
}


def programas():
    """Se copian tal cual, para que PyInstaller no los analice ni separe sus bibliotecas."""
    for programa, archivos in PROGRAMAS.items():
        for archivo in archivos:
            origen = RAIZ / "externos" / programa / archivo
            if not origen.is_file():
                raise SystemExit(f"Falta {origen}. Ejecuta antes preparar.ps1.")
            yield (f"externos/{programa}/{archivo}", str(origen), "DATA")


def version_de_windows():
    from PyInstaller.utils.win32 import versioninfo as v

    numeros = (*map(int, __version__.split(".")), 0)
    textos = {
        "FileDescription": "Tubos al compás",
        "FileVersion": __version__,
        "LegalCopyright": "GPL-3.0",
        "OriginalFilename": f"{NOMBRE}.exe",
        "ProductName": "Tubos al compás",
        "ProductVersion": __version__,
    }
    tabla = v.StringTable("0c0a04b0", [v.StringStruct(*par) for par in textos.items()])
    return v.VSVersionInfo(
        ffi=v.FixedFileInfo(filevers=numeros, prodvers=numeros),
        kids=[
            v.StringFileInfo([tabla]),
            v.VarFileInfo([v.VarStruct("Translation", [0x0C0A, 1200])]),
        ],
    )


en_windows = sys.platform == "win32"
analisis = Analysis(
    [str(RAIZ / "instalador" / "arranque.py")],
    pathex=[str(RAIZ / "backend")],
    datas=[(str(RAIZ / "frontend" / "dist"), "frontend/dist")],
    # Pillow trae también AVIF, que no se admite y ocupa varios megas.
    excludes=["tkinter", "PIL._avif", *ajenos()],
)
# La biblioteca para Android de pywebview.
datos = [dato for dato in analisis.datas if not dato[0].endswith(".jar")]
ejecutable = EXE(
    PYZ(analisis.pure),
    analisis.scripts,
    exclude_binaries=True,
    name=NOMBRE,
    console=False,
    upx=False,
    version=version_de_windows() if en_windows else None,
)
COLLECT(
    ejecutable,
    analisis.binaries,
    datos,
    list(programas()) if en_windows else [],
    name=NOMBRE,
    upx=False,
)
