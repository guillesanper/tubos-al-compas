"""WAV: bloques con un nombre de 4 letras y su tamaño."""

import struct

from tubos.audio.formatos.cabecera import ArchivoDanado, Cabecera, Datos, comprobar_duracion

# Lo que dejan en el tamaño los programas que no llegan a saberlo.
_SIN_TAMANO = (0, 0xFFFFFFFF)
_MARGEN = 0.001


def leer(datos: Datos, inicio: int) -> Cabecera:
    formato: tuple[int, int] | None = None
    tamano_largo: int | None = None
    posicion = inicio + 12
    while posicion + 8 <= len(datos):
        nombre, tamano = struct.unpack_from("<4sI", datos, posicion)
        contenido = posicion + 8
        if nombre == b"ds64" and contenido + 16 <= len(datos):
            # En los WAV de más de 4 GB el tamaño de verdad está aquí.
            (tamano_largo,) = struct.unpack_from("<Q", datos, contenido + 8)
        elif nombre == b"fmt " and contenido + 16 <= len(datos):
            _, canales, _, por_segundo = struct.unpack_from("<HHII", datos, contenido)
            formato = canales, por_segundo
        elif nombre == b"data":
            if formato is None or 0 in formato:
                break
            canales, por_segundo = formato
            if tamano == 0xFFFFFFFF and tamano_largo:
                tamano = tamano_largo
            hay = len(datos) - contenido
            if tamano in _SIN_TAMANO:
                tamano = hay
            segundos = tamano / por_segundo
            comprobar_duracion(hay / por_segundo, segundos, _MARGEN)
            return Cabecera("wav", canales, segundos)
        # Los bloques ocupan siempre un número par de bytes.
        posicion = contenido + tamano + tamano % 2
    raise ArchivoDanado("le falta la parte en la que está el sonido")
