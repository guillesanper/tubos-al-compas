"""Carpetas y programas externos que usa la aplicación."""

import contextlib
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

from tubos.errores import ErrorTubos

ES_WINDOWS = sys.platform == "win32"
NOMBRE_REGISTRO = "tubos.log"
_ANTIGUEDAD_MAXIMA = 7 * 24 * 3600


def empaquetada() -> bool:
    """Si es la versión instalada y no la del repositorio."""
    return hasattr(sys, "_MEIPASS")


def raiz() -> Path:
    """Raíz del repositorio o, en la versión instalada, la carpeta de recursos."""
    return Path(sys._MEIPASS) if empaquetada() else Path(__file__).resolve().parents[2]


def carpeta_frontend() -> Path:
    return raiz() / "frontend" / "dist"


def carpeta_datos() -> Path:
    if ES_WINDOWS:
        base = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
    else:
        base = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
    return base / "TubosAlCompas"


def carpeta_copias() -> Path:
    """Las copias automáticas. Son trabajo del usuario."""
    return carpeta_datos() / "copias"


def borrar_datos() -> None:
    """Borra lo que no sirve sin la aplicación. Lo pide el desinstalador.

    No borra las copias automáticas: son trabajo sin guardar.
    """
    base = carpeta_datos()
    shutil.rmtree(base / "temporales", ignore_errors=True)
    with contextlib.suppress(OSError):
        (base / NOMBRE_REGISTRO).unlink(missing_ok=True)
    with contextlib.suppress(OSError):
        # Solo si está vacía.
        carpeta_copias().rmdir()
    with contextlib.suppress(OSError):
        base.rmdir()


def crear_temporales_de_sesion(base: Path | None = None) -> Path:
    """Crea la carpeta temporal de esta sesión y borra las abandonadas.

    Una sesión que se cerró mal deja su carpeta. Solo se borran las que llevan
    una semana sin cambios, para no tocar las de otra ventana abierta.
    """
    base = base or carpeta_datos() / "temporales"
    try:
        base.mkdir(parents=True, exist_ok=True)
        nueva = Path(tempfile.mkdtemp(prefix="sesion-", dir=base))
    except OSError as fallo:
        raise temporales_sin_acceso(base) from fallo
    limite = time.time() - _ANTIGUEDAD_MAXIMA
    for carpeta in base.glob("sesion-*"):
        try:
            if carpeta.stat().st_mtime < limite:
                shutil.rmtree(carpeta, ignore_errors=True)
        except OSError:
            continue
    return nueva


def llevar_lo_temporal_a(carpeta: Path) -> None:
    """Desde ahora, este programa y los que abra dejan ahí sus archivos temporales.

    WebView2 guarda el perfil y lo que descarga en la carpeta temporal de Windows. Si la
    aplicación se cierra mal, nadie lo borraría. En la de la sesión se limpia con lo demás.
    """
    carpeta.mkdir(parents=True, exist_ok=True)
    os.environ.update(TEMP=str(carpeta), TMP=str(carpeta), TMPDIR=str(carpeta))
    tempfile.tempdir = str(carpeta)


def temporales_sin_acceso(carpeta: Path) -> ErrorTubos:
    return ErrorTubos(
        "temporales_sin_acceso",
        f"No se puede escribir en la carpeta de archivos temporales, {carpeta}.",
        "Comprueba que queda espacio en el disco y que tienes permiso para escribir en ella.",
    )


def buscar_programa(nombre: str) -> Path:
    """Devuelve la ruta de un programa externo, primero la copia propia.

    La versión instalada solo usa la suya: la del sistema puede ser cualquier otra.
    """
    propio = raiz() / "externos" / nombre / (f"{nombre}.exe" if ES_WINDOWS else nombre)
    if propio.is_file():
        return propio
    if empaquetada():
        raise ErrorTubos(
            "programa_no_encontrado",
            f"No se encuentra el programa {nombre}.",
            "Vuelve a instalar la aplicación.",
        )
    del_sistema = shutil.which(nombre)
    if del_sistema:
        return Path(del_sistema)
    solucion = (
        "Ejecuta preparar.ps1 para descargarlo."
        if ES_WINDOWS
        else "Instálalo con: sudo apt install ffmpeg rubberband-cli"
    )
    raise ErrorTubos("programa_no_encontrado", f"No se encuentra el programa {nombre}.", solucion)
