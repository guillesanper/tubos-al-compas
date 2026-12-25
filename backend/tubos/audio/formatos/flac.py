"""FLAC: el primer bloque dice cuántas muestras hay."""

from tubos.audio.formatos.cabecera import ArchivoDanado, Cabecera, Datos

# El número de muestras es exacto. Solo se deja sitio al redondeo de pasar a 48 kHz.
_MARGEN = 0.001


def leer(datos: Datos, inicio: int) -> Cabecera:
    # Tras la marca y los 4 bytes del bloque van 10 con tamaños que no hacen falta.
    campos = int.from_bytes(datos[inicio + 18 : inicio + 26], "big")
    frecuencia = campos >> 44
    canales = (campos >> 41 & 0b111) + 1
    muestras = campos & (1 << 36) - 1
    if not frecuencia:
        raise ArchivoDanado("no se entiende su comienzo")
    return Cabecera("flac", canales, muestras / frecuencia if muestras else None, _MARGEN)
