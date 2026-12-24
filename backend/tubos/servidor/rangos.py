"""Interpretación de la cabecera Range."""

import re

_RANGO = re.compile(r"bytes=(\d*)-(\d*)", re.ASCII)


class RangoImposible(Exception):
    """El rango pedido queda fuera del archivo."""


def interpretar_rango(cabecera: str | None, tamano: int) -> tuple[int, int] | None:
    """Devuelve (primero, último), ambos incluidos, o None para enviar todo.

    Los rangos múltiples o mal escritos se ignoran, como permite HTTP.
    """
    encontrado = _RANGO.fullmatch(cabecera.strip()) if cabecera else None
    if not encontrado:
        return None
    inicio, fin = encontrado.groups()
    if not inicio and not fin:
        return None
    if not inicio:
        cantidad = int(fin)
        if cantidad == 0 or tamano == 0:
            raise RangoImposible
        return max(0, tamano - cantidad), tamano - 1
    primero = int(inicio)
    if fin and int(fin) < primero:
        return None
    if primero >= tamano:
        raise RangoImposible
    return primero, min(int(fin), tamano - 1) if fin else tamano - 1
