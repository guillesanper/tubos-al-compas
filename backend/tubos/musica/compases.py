"""Compases y pulsos en ticks."""

from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from itertools import pairwise

from tubos.errores import ErrorTubos
from tubos.musica.tempo import TICKS_POR_NEGRA

_DENOMINADORES = (1, 2, 4, 8, 16, 32)
_COMPUESTOS = ((6, 8), (9, 8), (12, 8))


@dataclass(frozen=True)
class TipoCompas:
    numerador: int
    denominador: int

    def __post_init__(self) -> None:
        if self.numerador < 1 or self.denominador not in _DENOMINADORES:
            raise ErrorTubos(
                "compas_no_valido",
                f"El compás {self.numerador}/{self.denominador} no es válido.",
                "Usa un numerador positivo y un denominador 1, 2, 4, 8, 16 o 32.",
            )

    @property
    def es_compuesto(self) -> bool:
        return (self.numerador, self.denominador) in _COMPUESTOS

    @property
    def ticks(self) -> int:
        return self.numerador * self._ticks_por_figura

    @property
    def ticks_por_pulso(self) -> int:
        """En 6/8, 9/8 y 12/8 el pulso es la negra con puntillo."""
        return self._ticks_por_figura * (3 if self.es_compuesto else 1)

    @property
    def pulsos(self) -> int:
        return self.ticks // self.ticks_por_pulso

    @property
    def _ticks_por_figura(self) -> int:
        return 4 * TICKS_POR_NEGRA // self.denominador


@dataclass(frozen=True)
class CambioCompas:
    tick: int
    tipo: TipoCompas


@dataclass(frozen=True)
class PosicionPulso:
    """Pulso de la canción. El compás y el número empiezan en 1."""

    tick: int
    compas: int
    numero: int


def recorrer_pulsos(cambios: Sequence[CambioCompas], tick_final: int) -> Iterator[PosicionPulso]:
    """Da los pulsos anteriores a `tick_final`, en orden."""
    _comprobar(cambios)
    finales = [cambio.tick for cambio in cambios[1:]] + [None]
    compas = 1
    for cambio, fin in zip(cambios, finales, strict=True):
        limite = tick_final if fin is None else min(fin, tick_final)
        for inicio in range(cambio.tick, limite, cambio.tipo.ticks):
            for i in range(cambio.tipo.pulsos):
                tick = inicio + i * cambio.tipo.ticks_por_pulso
                if tick < limite:
                    yield PosicionPulso(tick, compas, i + 1)
            compas += 1


def _comprobar(cambios: Sequence[CambioCompas]) -> None:
    if not cambios or cambios[0].tick != 0:
        raise ErrorTubos(
            "compas_sin_inicio",
            "La canción no tiene un compás al principio.",
            "Indica el compás inicial en el tick 0.",
        )
    for a, b in pairwise(cambios):
        if b.tick <= a.tick:
            raise ErrorTubos(
                "compases_desordenados",
                "Los cambios de compás están desordenados o repetidos.",
                "Ordénalos por posición y deja uno solo en cada tick.",
            )
        if (b.tick - a.tick) % a.tipo.ticks:
            raise ErrorTubos(
                "cambio_a_mitad_de_compas",
                f"El cambio de compás del tick {b.tick} cae a mitad de un compás.",
                "Muévelo al principio de un compás.",
            )
