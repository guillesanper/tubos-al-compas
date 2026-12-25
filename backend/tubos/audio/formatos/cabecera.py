"""Lo común a todos los formatos."""

from dataclasses import dataclass
from mmap import mmap

Datos = bytes | mmap


class ArchivoDanado(Exception):
    """El archivo está cortado o dañado. El mensaje dice en qué se nota."""


@dataclass(frozen=True)
class Cabecera:
    formato: str
    """Nombre que da FFmpeg al formato."""
    canales: int
    segundos: float | None
    """Lo que debe durar. None si el archivo no lo dice."""
    margen: float | None = None
    """Segundos que puede faltar tras decodificarlo. None si no hace falta compararlo."""


def saltar_id3(datos: Datos, inicio: int) -> int:
    """Devuelve dónde acaban las etiquetas ID3v2 que haya en `inicio`."""
    while datos[inicio : inicio + 3] == b"ID3" and len(datos) >= inicio + 10:
        # El tamaño usa solo 7 bits de cada byte.
        tamano = 0
        for byte in datos[inicio + 6 : inicio + 10]:
            tamano = tamano << 7 | byte & 0x7F
        con_pie = datos[inicio + 5] & 0x10
        inicio += 10 + tamano + (10 if con_pie else 0)
    return inicio


def en_minutos(segundos: float) -> str:
    """Con décimas, para que se note la diferencia aunque falte poco."""
    decimas = round(segundos * 10)
    return f"{decimas // 600}:{decimas % 600 // 10:02},{decimas % 10}"


def comprobar_duracion(leidos: float, esperados: float, margen: float) -> None:
    if leidos < esperados - margen:
        raise ArchivoDanado(
            f"debería durar {en_minutos(esperados)} y solo se pueden leer {en_minutos(leidos)}"
        )
