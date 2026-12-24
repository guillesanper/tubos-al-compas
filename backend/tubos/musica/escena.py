"""Construcción de la escena: pasa la canción de ticks a segundos."""

from collections.abc import Sequence
from dataclasses import dataclass

from tubos.contratos import Compas, Escena, Golpe, Pulso, Tubo
from tubos.errores import ErrorTubos
from tubos.musica.compases import CambioCompas, recorrer_pulsos
from tubos.musica.tempo import MapaTempo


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
    tick_final: int,
) -> Escena:
    """La escena dura hasta `tick_final`, sin pulso ni línea de compás en ese instante."""
    if tick_final <= 0:
        raise ErrorTubos(
            "cancion_vacia",
            "La canción no tiene duración.",
            "Indica un final posterior al principio.",
        )
    alturas = {tubo.midi for tubo in tubos}
    for nota in notas:
        if nota.midi not in alturas:
            raise ErrorTubos(
                "nota_sin_tubo",
                f"No hay ningún tubo para la nota MIDI {nota.midi} (tick {nota.tick}).",
                "Cambia la nota o transporta la canción al rango de los tubos.",
            )
        if not 0 <= nota.tick < tick_final:
            raise ErrorTubos(
                "nota_fuera_de_la_cancion",
                f"La nota del tick {nota.tick} queda fuera de la canción.",
                "Mueve la nota o alarga la canción.",
            )

    pulsos = list(recorrer_pulsos(compases, tick_final))
    return Escena(
        titulo=titulo,
        duracion=tempo.a_segundos(tick_final),
        tubos=list(tubos),
        golpes=[
            Golpe(t=tempo.a_segundos(nota.tick), midi=nota.midi)
            for nota in sorted(notas, key=lambda nota: (nota.tick, nota.midi))
        ],
        pulsos=[Pulso(t=tempo.a_segundos(p.tick), numero=p.numero) for p in pulsos],
        compases=[
            Compas(t=tempo.a_segundos(p.tick), numero=p.compas) for p in pulsos if p.numero == 1
        ],
    )
