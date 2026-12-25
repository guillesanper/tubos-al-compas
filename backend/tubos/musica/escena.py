"""Construcción de la escena: pasa la canción de ticks a segundos."""

from collections.abc import Sequence
from dataclasses import dataclass

from tubos.contratos import Compas, Escena, Golpe, Pulso, Tubo
from tubos.errores import ErrorTubos
from tubos.musica.compases import CambioCompas, recorrer_pulsos
from tubos.musica.tempo import MapaTempo

_REDONDEO = 1e-9
"""Lo que se puede perder al sumar segundos. Sin él, faltaría algún golpe del segundo 0."""


@dataclass(frozen=True)
class Nota:
    tick: int
    midi: int


def construir_escena(
    titulo: str,
    tubos: Sequence[Tubo],
    notas: Sequence[Nota],
    tempo: MapaTempo,
    compases: Sequence[CambioCompas],
    duracion: float,
    desplazo: float = 0,
    compases_previos: int = 0,
) -> Escena:
    """La escena dura lo que el audio: `duracion`, en segundos.

    `desplazo` es el segundo del audio en el que cae el tick 0. Es negativo si la cuadrícula
    empieza antes que el audio. Lo que quede fuera del audio no entra en la escena.

    Los `compases_previos` son los que hay antes del compás 1. Tienen notas, pero no líneas.
    """
    if duracion <= 0:
        raise ErrorTubos(
            "cancion_vacia",
            "La canción no tiene duración.",
            "Elige otra canción.",
        )
    alturas = {tubo.midi for tubo in tubos}
    for nota in notas:
        if nota.midi not in alturas:
            raise ErrorTubos(
                "nota_sin_tubo",
                f"No hay ningún tubo para la nota MIDI {nota.midi} (tick {nota.tick}).",
                "Cambia la nota o transporta la canción al rango de los tubos.",
            )

    def situar(tick: int) -> float | None:
        """Segundo del audio en el que cae, o nulo si queda fuera."""
        t = desplazo + tempo.a_segundos(tick)
        if -_REDONDEO < t < 0:
            t = 0.0
        return t if 0 <= t < duracion else None

    golpes = [
        Golpe(t=t, midi=nota.midi)
        for nota in sorted(notas, key=lambda nota: (nota.tick, nota.midi))
        if (t := situar(nota.tick)) is not None
    ]
    # Un tick de más: `a_ticks` redondea, y `situar` ya quita lo que sobra.
    tick_final = tempo.a_ticks(max(0, duracion - desplazo)) + 1
    pulsos = [
        (t, pulso.compas - compases_previos, pulso.numero)
        for pulso in recorrer_pulsos(compases, tick_final)
        if pulso.compas > compases_previos and (t := situar(pulso.tick)) is not None
    ]
    return Escena(
        titulo=titulo,
        duracion=duracion,
        tubos=list(tubos),
        golpes=golpes,
        pulsos=[Pulso(t=t, numero=numero) for t, _, numero in pulsos],
        compases=[Compas(t=t, numero=compas) for t, compas, numero in pulsos if numero == 1],
    )


def escena_sin_ritmo(titulo: str, tubos: Sequence[Tubo], duracion: float) -> Escena:
    """La de una canción de la que todavía no se conocen ni el tempo ni las notas."""
    return Escena(
        titulo=titulo, duracion=duracion, tubos=list(tubos), golpes=[], pulsos=[], compases=[]
    )
