"""Qué dice de sí mismo cada archivo de audio, sin decodificarlo.

FFmpeg da por buenos los archivos cortados o dañados: decodifica lo que puede y termina
sin error. Por eso aquí se comprueba que el archivo está entero y cuánto debe durar.
"""

import re
from collections.abc import Callable

from tubos.audio.formatos import flac, mp3, ogg, wav
from tubos.audio.formatos.cabecera import ArchivoDanado, Cabecera, Datos, saltar_id3

__all__ = ["ArchivoDanado", "Cabecera", "leer_cabecera"]

_MARCAS: tuple[tuple[re.Pattern[bytes], Callable[[Datos, int], Cabecera]], ...] = (
    (re.compile(rb"(RIFF|RF64)....WAVE", re.DOTALL), wav.leer),
    (re.compile(rb"fLaC"), flac.leer),
    (re.compile(rb"OggS"), ogg.leer),
)


def leer_cabecera(datos: Datos) -> Cabecera | None:
    """Mira el contenido, no el nombre. Devuelve None si no es ninguno de los formatos.

    Lanza `ArchivoDanado` si lo es, pero está cortado o dañado.
    """
    inicio = saltar_id3(datos, 0)
    if inicio and inicio >= len(datos):
        raise ArchivoDanado("le falta el final")
    for marca, leer in _MARCAS:
        if marca.match(datos, inicio):
            return leer(datos, inicio)
    # Un MP3 no empieza por una marca: hay que buscar sus tramas.
    return mp3.leer(datos, inicio)
