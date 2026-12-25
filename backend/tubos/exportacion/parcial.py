"""Escritura de un archivo del usuario sin tocar el anterior hasta el final."""

import contextlib
import time
import uuid
from collections.abc import Iterator
from pathlib import Path

from tubos.exportacion.destinos import archivo_en_uso


def _borrar(ruta: Path) -> None:
    """En Windows, el antivirus puede retener un momento un archivo recién escrito."""
    for _ in range(10):
        with contextlib.suppress(OSError):
            ruta.unlink(missing_ok=True)
            return
        time.sleep(0.1)


@contextlib.contextmanager
def escribir_aparte(destino: Path) -> Iterator[Path]:
    """Da otro nombre para escribir y, si todo va bien, lo cambia por el de `destino`.

    Está en la misma carpeta: así el cambio de nombre es inmediato. Si algo falla o se
    cancela, no queda nada y el archivo que hubiera antes sigue igual.
    """
    parcial = destino.with_name(f".tubos-{uuid.uuid4().hex}.parcial")
    try:
        yield parcial
        try:
            parcial.replace(destino)
        except OSError as fallo:
            raise archivo_en_uso(destino) from fallo
    finally:
        _borrar(parcial)
