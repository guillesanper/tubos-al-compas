"""OGG: páginas numeradas, cada una con su código de comprobación."""

import struct
import zlib
from dataclasses import dataclass

from tubos.audio.formatos.cabecera import ArchivoDanado, Cabecera, Datos

_MARCA = b"OggS"
_CABECERA = struct.Struct("<4sBBqIIIB")
_ULTIMA = 0x04
_AL_REVES = bytes(int(f"{byte:08b}"[::-1], 2) for byte in range(256))


@dataclass
class _Flujo:
    paginas: int = 0
    muestras: int = 0
    terminado: bool = False


def _codigo(pagina: bytes) -> int:
    """Es el CRC-32 de zlib con los bits al revés y sin sus inversiones."""
    crc = zlib.crc32(pagina.translate(_AL_REVES), 0xFFFFFFFF) ^ 0xFFFFFFFF
    return int(f"{crc:032b}"[::-1], 2)


def _leer_sonido(paquete: bytes) -> tuple[int, int] | None:
    """Canales y muestras por segundo, si es el comienzo de un sonido Vorbis u Opus."""
    if paquete.startswith(b"\x01vorbis") and len(paquete) >= 16:
        canales, frecuencia = struct.unpack_from("<BI", paquete, 11)
        return (canales, frecuencia) if canales and frecuencia else None
    if paquete.startswith(b"OpusHead") and len(paquete) >= 10 and paquete[9]:
        # Cuenta siempre a 48 kHz, sea cual sea la frecuencia del original.
        return paquete[9], 48_000
    return None


def leer(datos: Datos, inicio: int) -> Cabecera:
    flujos: dict[int, _Flujo] = {}
    sonido: tuple[int, int, _Flujo] | None = None
    posicion = inicio
    while posicion < len(datos):
        if datos[posicion : posicion + 4] != _MARCA:
            # Puede haber algo añadido al final, pero no entre dos páginas.
            if datos.find(_MARCA, posicion) >= 0:
                raise ArchivoDanado("hay un trozo que no se puede leer")
            break
        contenido = posicion + _CABECERA.size
        if contenido > len(datos):
            raise ArchivoDanado("le falta el final")
        _, _, avisos, muestras, numero, orden, codigo, trozos = _CABECERA.unpack_from(
            datos, posicion
        )
        comienzo = contenido + trozos
        fin = comienzo + sum(datos[contenido:comienzo])
        if fin > len(datos):
            raise ArchivoDanado("le falta el final")
        pagina = datos[posicion:fin]
        # El código se calcula con su propio hueco a cero.
        if _codigo(pagina[:22] + bytes(4) + pagina[26:]) != codigo:
            raise ArchivoDanado("hay un trozo que no se puede leer")
        flujo = flujos.get(numero)
        if flujo is None:
            flujo = flujos[numero] = _Flujo()
            encontrado = _leer_sonido(datos[comienzo:fin])
            if encontrado and sonido is None:
                sonido = *encontrado, flujo
        elif orden != flujo.paginas:
            raise ArchivoDanado("le falta un trozo")
        flujo.paginas = orden + 1
        flujo.muestras = max(flujo.muestras, muestras)
        flujo.terminado = bool(avisos & _ULTIMA)
        posicion = fin
    if not all(flujo.terminado for flujo in flujos.values()):
        raise ArchivoDanado("le falta el final")
    if sonido is None:
        raise ArchivoDanado("no contiene sonido Vorbis ni Opus")
    canales, frecuencia, flujo = sonido
    # No hay que comparar la duración: las páginas ya se han comprobado una a una.
    return Cabecera("ogg", canales, flujo.muestras / frecuencia)
