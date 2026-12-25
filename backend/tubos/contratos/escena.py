"""Contrato de la escena: todo lo que el motor de dibujo necesita saber.

Los tiempos van en segundos desde el inicio del audio. Los ticks no salen del backend.
"""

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


class Proyecto(Contrato):
    """Lo que está abierto: una canción, propia o la de demostración, y su animación."""

    cancion: AudioImportado
    # Dura lo mismo que la canción. Su título se puede cambiar; el nombre de la canción, no.
    escena: Escena
