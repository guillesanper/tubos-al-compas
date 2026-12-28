"""Contrato de la escena: todo lo que el motor de dibujo necesita saber.

Los tiempos van en segundos desde el inicio del audio. Los ticks no salen del backend.
"""

from enum import StrEnum
from itertools import pairwise
from typing import Annotated, Self

from pydantic import Field, model_validator

from tubos.contratos.modelos import AudioImportado, Contrato

Segundos = Annotated[float, Field(ge=0, allow_inf_nan=False)]
NotaMidi = Annotated[int, Field(ge=0, le=127)]


class Tubo(Contrato):
    midi: NotaMidi
    nombre: str
    color: str = Field(pattern=r"^#[0-9a-f]{6}$")
    # Relativa al tubo de Do4, que mide 1.
    longitud: float = Field(gt=0, allow_inf_nan=False)


DIATONICOS = (60, 62, 64, 65, 67, 69, 71, 72)
"""Notas MIDI de los ocho tubos de partida, de Do4 a Do5."""


class Instrumento(Contrato):
    """Los tubos que se tienen, según su nota MIDI: de Do3 a Do6."""

    tubos: list[Annotated[int, Field(ge=48, le=84)]] = Field(min_length=1, max_length=37)

    @model_validator(mode="after")
    def _comprobar(self) -> Self:
        if len(set(self.tubos)) != len(self.tubos):
            raise ValueError("Hay dos tubos con la misma nota.")
        return self


class Golpe(Contrato):
    t: Segundos
    midi: NotaMidi


class Pulso(Contrato):
    t: Segundos
    # Posición dentro del compás. El 1 coincide con la línea de compás.
    numero: int = Field(ge=1)


class Compas(Contrato):
    t: Segundos
    numero: int = Field(ge=1)


class Escena(Contrato):
    titulo: str
    duracion: float = Field(gt=0, allow_inf_nan=False)
    tubos: list[Tubo] = Field(min_length=1)
    golpes: list[Golpe]
    pulsos: list[Pulso]
    compases: list[Compas]

    @model_validator(mode="after")
    def _comprobar(self) -> Self:
        alturas = {tubo.midi for tubo in self.tubos}
        if len(alturas) != len(self.tubos):
            raise ValueError("Hay dos tubos con la misma nota.")
        if any(golpe.midi not in alturas for golpe in self.golpes):
            raise ValueError("Hay un golpe para una nota sin tubo.")
        for nombre in ("golpes", "pulsos", "compases"):
            tiempos = [elemento.t for elemento in getattr(self, nombre)]
            if any(a > b for a, b in pairwise(tiempos)):
                raise ValueError(f"Los {nombre} no están ordenados por tiempo.")
            if tiempos and tiempos[-1] > self.duracion:
                raise ValueError(f"Hay {nombre} después del final.")
        return self


class Ritmo(Contrato):
    """Tempo fijo, compás y sitio del compás 1. Con esto se sitúa la cuadrícula en el audio."""

    # Siempre en negras, también en 6/8.
    negras_por_minuto: float = Field(gt=0, le=1000, allow_inf_nan=False)
    numerador: int = Field(ge=1, le=32)
    denominador: int = Field(ge=1, le=32)
    # Segundo del audio en el que empieza.
    compas_1: Segundos
    # Cuánto puede equivocarse el tempo, en tanto por uno. Baja al marcar compases lejanos.
    margen: float = Field(gt=0, lt=1)


class CompasElegido(Contrato):
    numerador: int = Field(ge=1, le=32)
    denominador: int = Field(ge=1, le=32)


class Deteccion(StrEnum):
    """Qué ha pasado al buscar el ritmo de una canción."""

    ENCONTRADO = "encontrado"
    # Se adelanta o se atrasa: no hay un tempo que valga para toda.
    VARIABLE = "variable"
    SIN_PULSO = "sin_pulso"


class Nota(Contrato):
    # Desde el compás 1. Es negativo en la anacrusa.
    tick: int
    duracion: int = Field(gt=0)
    midi: NotaMidi


class Partitura(Contrato):
    # Nulo mientras no se conoce. Sin él no hay dónde poner las notas.
    ritmo: Ritmo | None
    notas: list[Nota]


class Onda(Contrato):
    """Forma de onda reducida, para dibujarla."""

    # Dos enteros de 8 bits con signo por tramo, el mínimo y el máximo, seguidos.
    direccion: str
    tramos_por_segundo: int


class Proyecto(Contrato):
    """Lo que está abierto: una canción, propia o la de demostración, y su animación."""

    cancion: AudioImportado
    onda: Onda
    partitura: Partitura
    # Dura lo mismo que la canción. Su título se puede cambiar; el nombre de la canción, no.
    escena: Escena
    # Nulo si no se ha buscado: en la demostración y en los proyectos guardados ya se sabe.
    deteccion: Deteccion | None = None
