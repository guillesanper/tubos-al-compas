"""Mapa de tempo: conversión entre ticks y segundos."""

from bisect import bisect_right
from collections.abc import Sequence
from dataclasses import dataclass
from itertools import pairwise
from math import isfinite

from tubos.errores import ErrorTubos

TICKS_POR_NEGRA = 480


@dataclass(frozen=True)
class CambioTempo:
    """Tempo que rige desde un tick.

    Se mide siempre en negras por minuto, también en los compases compuestos:
    negra con puntillo = 60 equivale a 90 negras por minuto.
    """

    tick: int
    negras_por_minuto: float


class MapaTempo:
    def __init__(self, cambios: Sequence[CambioTempo]) -> None:
        _comprobar(cambios)
        self._ticks = [cambio.tick for cambio in cambios]
        self._segundos_por_tick = [
            60 / (cambio.negras_por_minuto * TICKS_POR_NEGRA) for cambio in cambios
        ]
        # Segundo en que empieza cada tramo.
        self._inicios = [0.0]
        for (a, b), paso in zip(pairwise(self._ticks), self._segundos_por_tick, strict=False):
            self._inicios.append(self._inicios[-1] + (b - a) * paso)

    def a_segundos(self, tick: int) -> float:
        if tick < 0:
            raise ValueError("El tick no puede ser negativo.")
        i = bisect_right(self._ticks, tick) - 1
        return self._inicios[i] + (tick - self._ticks[i]) * self._segundos_por_tick[i]

    def a_ticks(self, segundos: float) -> int:
        """Devuelve el tick más cercano."""
        if not isfinite(segundos) or segundos < 0:
            raise ValueError("Los segundos deben ser un número finito y no negativo.")
        i = bisect_right(self._inicios, segundos) - 1
        return self._ticks[i] + round((segundos - self._inicios[i]) / self._segundos_por_tick[i])


def _comprobar(cambios: Sequence[CambioTempo]) -> None:
    if not cambios or cambios[0].tick != 0:
        raise ErrorTubos(
            "tempo_sin_inicio",
            "La canción no tiene un tempo al principio.",
            "Indica el tempo inicial en el tick 0.",
        )
    if any(a.tick >= b.tick for a, b in pairwise(cambios)):
        raise ErrorTubos(
            "tempo_desordenado",
            "Los cambios de tempo están desordenados o repetidos.",
            "Ordénalos por posición y deja uno solo en cada tick.",
        )
    for cambio in cambios:
        if not isfinite(cambio.negras_por_minuto) or cambio.negras_por_minuto <= 0:
            raise ErrorTubos(
                "tempo_no_valido",
                f"El tempo del tick {cambio.tick} no es válido: {cambio.negras_por_minuto}.",
                "Usa un número de negras por minuto mayor que cero.",
            )
