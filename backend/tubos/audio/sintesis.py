"""Síntesis de sonidos sencillos con NumPy.

No depende del azar ni del reloj: las mismas notas dan siempre el mismo audio.
"""

import wave
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from tubos.musica.tempo import MapaTempo

MUESTRAS_POR_SEGUNDO = 48_000
_PICO = 0.8
_APAGADO = 0.05
_SEMILLA_DEL_IMPACTO = 1


@dataclass(frozen=True)
class Timbre:
    volumen: float
    armonicos: tuple[tuple[float, float], ...]
    """Volumen y segundos de caída de cada armónico, empezando por el fundamental."""
    subida: float
    """Segundos que tarda en alcanzar todo su volumen."""
    impacto: float = 0
    """Volumen del ruido breve del golpe."""


TUBO = Timbre(
    volumen=1,
    armonicos=((1, 0.6), (0.4, 0.3), (0.2, 0.16), (0.08, 0.09)),
    subida=0.002,
    impacto=0.3,
)
ACOMPANAMIENTO = Timbre(
    volumen=0.16,
    armonicos=((1, 1.2), (0.5, 0.8), (0.25, 0.5)),
    subida=0.02,
)


@dataclass(frozen=True)
class Sonido:
    tick: int
    ticks: int
    midi: int
    timbre: Timbre


def sintetizar(sonidos: Sequence[Sonido], tempo: MapaTempo, tick_final: int) -> np.ndarray:
    """Devuelve el audio en un canal de 16 bits, desde el tick 0 hasta `tick_final`."""
    mezcla = np.zeros(_muestra(tempo, tick_final))
    for sonido in sonidos:
        inicio = _muestra(tempo, sonido.tick)
        fin = min(_muestra(tempo, sonido.tick + sonido.ticks), len(mezcla))
        mezcla[inicio:fin] += _onda(sonido.midi, sonido.timbre, fin - inicio)
    pico = np.abs(mezcla).max(initial=0)
    if pico:
        mezcla *= _PICO / pico
    return np.round(mezcla * 32767).astype("<i2")


def escribir_wav(ruta: Path, muestras: np.ndarray) -> None:
    with wave.open(str(ruta), "wb") as archivo:
        archivo.setnchannels(1)
        archivo.setsampwidth(2)
        archivo.setframerate(MUESTRAS_POR_SEGUNDO)
        archivo.writeframes(muestras.astype("<i2").tobytes())


def _muestra(tempo: MapaTempo, tick: int) -> int:
    return round(tempo.a_segundos(tick) * MUESTRAS_POR_SEGUNDO)


def _onda(midi: int, timbre: Timbre, cantidad: int) -> np.ndarray:
    t = np.arange(cantidad) / MUESTRAS_POR_SEGUNDO
    frecuencia = 440 * 2 ** ((midi - 69) / 12)
    onda = np.zeros(cantidad)
    for numero, (volumen, caida) in enumerate(timbre.armonicos, start=1):
        onda += volumen * np.sin(2 * np.pi * frecuencia * numero * t) * np.exp(-t / caida)
    onda *= np.minimum(1, t / timbre.subida)
    if timbre.impacto:
        # Siempre el mismo ruido, para que el resultado se pueda repetir.
        ruido = np.random.default_rng(_SEMILLA_DEL_IMPACTO).uniform(-1, 1, cantidad)
        onda += timbre.impacto * ruido * np.exp(-t / 0.004)
    # Se apaga antes de acabar para que el corte no suene como otro golpe.
    onda *= np.minimum(1, t[::-1] / _APAGADO)
    return timbre.volumen * onda
