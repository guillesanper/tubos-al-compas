"""Canciones inventadas de tempo conocido, para medir si se detecta.

Cada estilo es un caso distinto: con batería o sin ella, con el peso fuera del pulso, a tres...
Los músicos se equivocan unos milisegundos, hay una voz que no sigue el ritmo y una entrada en
silencio. Con la misma semilla, siempre sale la misma canción.
"""

from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from tubos.audio.sintesis import MUESTRAS_POR_SEGUNDO as FRECUENCIA
from tubos.audio.sintesis import escribir_wav

_ERROR_DEL_MUSICO = 0.006
_ACORDES = ((48, 52, 55), (45, 48, 52), (41, 45, 48), (43, 47, 50))
_ESCALA = (60, 62, 64, 65, 67, 69, 71, 72)


@dataclass(frozen=True)
class Estilo:
    pulsos: int
    """Por compás."""
    bombo: tuple[float, ...] = ()
    caja: tuple[float, ...] = ()
    platillo: tuple[float, ...] = ()
    bajo: tuple[float, ...] = (0,)
    acorde: tuple[float, ...] = (0,)
    melodia: tuple[float, ...] = ()
    suave: bool = False
    """Los acordes entran poco a poco, sin golpe."""


ESTILOS = {
    "pop": Estilo(
        4,
        bombo=(0, 2, 2.5),
        caja=(1, 3),
        platillo=tuple(np.arange(0, 4, 0.5)),
        bajo=(0, 1.5, 2),
        melodia=(0, 1, 1.5, 2.5, 3),
    ),
    "electronica": Estilo(
        4, bombo=(0, 1, 2, 3), platillo=(0.5, 1.5, 2.5, 3.5), bajo=(0.5, 1.5, 2.5, 3.5)
    ),
    "infantil": Estilo(4, bajo=(0, 2), melodia=(0, 1, 2, 3)),
    "balada": Estilo(4, bombo=(0,), caja=(2,), melodia=(0, 1.5, 2, 3), suave=True),
    "reggae": Estilo(
        4,
        bombo=(2,),
        caja=(2,),
        platillo=(0, 1, 2, 3),
        bajo=(0, 1.5, 2.5),
        acorde=(0.5, 1.5, 2.5, 3.5),
    ),
    "swing": Estilo(
        4,
        bombo=(0, 2),
        caja=(1, 3),
        platillo=(0, 1, 1 + 2 / 3, 2, 3, 3 + 2 / 3),
        bajo=(0, 1, 2, 3),
        melodia=(0, 2 / 3, 1, 2 + 2 / 3),
    ),
    "vals": Estilo(3, bajo=(0,), acorde=(1, 2), melodia=(0, 1, 2)),
}


@dataclass(frozen=True)
class Cancion:
    onda: np.ndarray = field(repr=False)
    pulsos: np.ndarray = field(repr=False)
    """Segundos en los que cae cada pulso, sin los errores de los músicos."""
    por_compas: int

    def guardar(self, ruta: Path) -> Path:
        escribir_wav(ruta, self.onda)
        return ruta


def _tono(midi: float, segundos: float, caida: float, subida: float = 0.003) -> np.ndarray:
    t = np.arange(int(segundos * FRECUENCIA)) / FRECUENCIA
    hercios = 440 * 2 ** ((midi - 69) / 12)
    onda = sum(np.sin(2 * np.pi * hercios * n * t) / n**1.5 for n in range(1, 6))
    return onda * np.minimum(1, t / subida) * np.exp(-t / caida) * np.minimum(1, t[::-1] / 0.02)


def _ruido(azar: np.random.Generator, caida: float, agudo: bool) -> np.ndarray:
    t = np.arange(int(caida * 6 * FRECUENCIA)) / FRECUENCIA
    onda = azar.normal(0, 0.4, len(t))
    if agudo:
        onda = np.diff(onda, prepend=0)
    return onda * np.exp(-t / caida)


def _bombo() -> np.ndarray:
    t = np.arange(int(0.25 * FRECUENCIA)) / FRECUENCIA
    return np.sin(2 * np.pi * (50 * t + 4 * (1 - np.exp(-t / 0.03)))) * np.exp(-t / 0.09)


def crear(
    nombre: str,
    tempo: float,
    segundos: float = 60,
    semilla: int = 0,
    cambio: Callable[[float], float] = lambda parte: 1,
) -> Cancion:
    """`cambio` dice por cuánto se multiplica el tempo en cada parte de la canción, de 0 a 1."""
    estilo = ESTILOS[nombre]
    azar = np.random.default_rng(semilla)
    entrada = azar.uniform(0.1, 1.5)
    pulsos = [entrada]
    while pulsos[-1] < segundos - 1:
        pulsos.append(pulsos[-1] + 60 / tempo / cambio(pulsos[-1] / segundos))
    pulsos = np.array(pulsos)
    onda = np.zeros(int((segundos + 3) * FRECUENCIA))
    compases = (len(pulsos) - 1) // estilo.pulsos

    def poner(compas: int, posicion: float, sonido: np.ndarray, volumen: float) -> None:
        en_punto = np.interp(compas * estilo.pulsos + posicion, np.arange(len(pulsos)), pulsos)
        desde = int(max(0, en_punto + azar.normal(0, _ERROR_DEL_MUSICO)) * FRECUENCIA)
        cabe = onda[desde : desde + len(sonido)]
        cabe += sonido[: len(cabe)] * volumen * azar.uniform(0.75, 1.1)

    un_pulso = 60 / tempo
    for compas in range(compases):
        # Los cuatro primeros compases van sin batería, y en cada ocho hay uno que cambia.
        bateria = compas >= 4
        acorde = _ACORDES[compas % 4]
        for posicion in estilo.bombo if bateria else ():
            poner(compas, posicion, _bombo(), 0.9)
        for posicion in estilo.caja if bateria else ():
            poner(compas, posicion, _ruido(azar, 0.05, False), 0.7)
        for posicion in estilo.platillo if bateria else ():
            poner(compas, posicion, _ruido(azar, 0.02, True), 0.3)
        if bateria and estilo.caja and compas % 8 == 7:
            for posicion in np.arange(estilo.pulsos - 1, estilo.pulsos, 0.25):
                poner(compas, posicion, _ruido(azar, 0.05, False), 0.6)
        for posicion in estilo.bajo:
            poner(compas, posicion, _tono(acorde[0] - 12, un_pulso, 0.5), 0.5)
        for posicion in estilo.acorde:
            largo = un_pulso * (estilo.pulsos if len(estilo.acorde) == 1 else 0.5)
            subida = 0.15 if estilo.suave else 0.005
            for midi in acorde:
                poner(compas, posicion, _tono(midi + 12, largo, largo, subida), 0.15)
        for posicion in estilo.melodia:
            if azar.random() < 0.85:
                poner(compas, posicion, _tono(azar.choice(_ESCALA), un_pulso, 0.4), 0.35)
    # La voz: notas con vibrato que entran cuando quieren.
    t = 0.0
    while t < segundos:
        largo = azar.uniform(0.2, 1.2)
        tiempos = np.arange(int(largo * FRECUENCIA)) / FRECUENCIA
        hercios = 440 * 2 ** ((azar.choice(_ESCALA) - 69) / 12)
        fase = 2 * np.pi * hercios * tiempos + 0.8 * np.sin(2 * np.pi * 5.5 * tiempos)
        voz = (np.sin(fase) + 0.4 * np.sin(2 * fase)) * np.minimum(1, tiempos / 0.05)
        desde = int(t * FRECUENCIA)
        onda[desde : desde + len(voz)] += 0.15 * voz * np.minimum(1, tiempos[::-1] / 0.05)
        t += largo + azar.exponential(0.4)
    onda *= 28000 / np.abs(onda).max()
    return Cancion(onda.astype("<i2"), pulsos, estilo.pulsos)
