"""Marca una carpeta como usada por esta ventana.

El sistema quita la marca al terminar el proceso, también si termina mal: así se distingue
una carpeta abandonada de la de otra ventana abierta.
"""

import contextlib
from pathlib import Path
from typing import BinaryIO

from tubos.rutas import ES_WINDOWS

if ES_WINDOWS:
    import msvcrt
else:
    import fcntl

_NOMBRE = "en_uso"


def reservar(carpeta: Path) -> BinaryIO | None:
    """Nulo si la tiene otra ventana. Se libera cerrando el archivo devuelto."""
    try:
        archivo = (carpeta / _NOMBRE).open("ab")
    except OSError:
        return None
    try:
        if ES_WINDOWS:
            archivo.seek(0)
            msvcrt.locking(archivo.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            fcntl.flock(archivo, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        with contextlib.suppress(OSError):
            archivo.close()
        return None
    return archivo
