"""Escena de varios minutos, con su audio, para medir la sincronía de una exportación.

Alterna un compás de negras sueltas, que son las que se miden, con otro denso, de corcheas y
acordes, para que el dibujo y el codificador trabajen como con una canción. Las negras
quedan separadas más de medio segundo. El tempo no encaja con los fotogramas y cambia a
mitad: así los golpes caen en cualquier punto entre dos fotogramas.
"""

import math
from dataclasses import dataclass
from pathlib import Path

from tubos.audio.sintesis import ACOMPANAMIENTO, TUBO, Sonido, escribir_wav, sintetizar
from tubos.contratos import Escena
from tubos.instrumentos.tubos import tubos_diatonicos
from tubos.musica.compases import CambioCompas, TipoCompas
from tubos.musica.escena import Nota, construir_escena
from tubos.musica.tempo import TICKS_POR_NEGRA, CambioTempo, MapaTempo

_NEGRA = TICKS_POR_NEGRA
_COMPAS = 4 * _NEGRA
_TEMPOS = (97, 113)
_ACORDES = ((48, 52, 55), (43, 50, 55))


@dataclass(frozen=True)
class CancionLarga:
    tempo: MapaTempo
    tick_final: int
    notas: list[Nota]

    def escena(self) -> Escena:
        return construir_escena(
            titulo="Medida de sincronía",
            tubos=tubos_diatonicos(),
            notas=self.notas,
            tempo=self.tempo,
            compases=[CambioCompas(0, TipoCompas(4, 4))],
            duracion=self.tempo.a_segundos(self.tick_final),
        )

    def crear_audio(self, ruta: Path) -> None:
        """Los mismos golpes que la escena, más un acompañamiento suave."""
        golpes = [Sonido(nota.tick, _NEGRA // 2, nota.midi, TUBO) for nota in self.notas]
        acordes = [
            Sonido(tick, _COMPAS // 2, midi, ACOMPANAMIENTO)
            for i, tick in enumerate(range(0, self.tick_final, _COMPAS // 2))
            for midi in _ACORDES[i % 2]
        ]
        escribir_wav(ruta, sintetizar(golpes + acordes, self.tempo, self.tick_final))


def crear_cancion(segundos: float) -> CancionLarga:
    """Dura `segundos` o, para acabar con un compás de negras completo, algo más."""
    duracion_media = sum(4 * 60 / tempo for tempo in _TEMPOS) / 2
    compases = max(2, math.ceil(segundos / duracion_media))
    # Empieza y termina con negras sueltas: hacen falta para medir el principio y el final.
    compases += 1 - compases % 2
    cambio = compases // 2 * _COMPAS
    alturas = [tubo.midi for tubo in tubos_diatonicos()]
    notas = []
    for compas in range(compases):
        inicio = compas * _COMPAS
        if compas % 2 == 0:
            # Todos los tubos, cada vez en otro orden.
            grados = [(compas // 2 * 3 + pulso * 5) % 8 for pulso in range(4)]
            notas += [
                Nota(inicio + pulso * _NEGRA, alturas[grado]) for pulso, grado in enumerate(grados)
            ]
            continue
        # Las corcheas acaban antes que el compás, para no pisar la negra siguiente.
        for i in range(7):
            grados = {i, (i + 2) % 8, (i + 4) % 8} if i % 4 == 0 else {i}
            notas += [Nota(inicio + i * _NEGRA // 2, alturas[grado]) for grado in sorted(grados)]
    tempo = MapaTempo([CambioTempo(0, _TEMPOS[0]), CambioTempo(cambio, _TEMPOS[1])])
    return CancionLarga(tempo, compases * _COMPAS, notas)
