"""Cuánto golpea la música en cada instante: la base para encontrar su pulso."""

import wave
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from tubos.trabajos.contexto import ContextoTrabajo

POR_SEGUNDO = 200
"""Medidas por segundo."""
SEGUNDOS_MAXIMOS = 900
"""Con un cuarto de hora sobra para saber el tempo, y la memoria no crece sin límite."""
_VENTANA = 1024
_BANDAS = 24
_GRAVES = 150
"""Hercios. Por debajo están el bombo y el bajo, que suelen marcar el principio del compás."""
_DE_UNA_VEZ = 4000
_GOLPE_MINIMO = 0.03
"""Lo que mide un golpe flojo. Una canción muy baja pasa de 0,1; una nota sostenida, ni 0,01."""
_RETRASO = 0.0067
"""Segundos que se adelanta la medida a un golpe seco, según las pruebas."""


@dataclass(frozen=True)
class Ataques:
    todos: np.ndarray
    graves: np.ndarray

    @property
    def segundos(self) -> float:
        return len(self.todos) / POR_SEGUNDO

    def instante(self, posicion: float) -> float:
        """Segundo del audio al que corresponde una posición de la lista."""
        return posicion / POR_SEGUNDO + _RETRASO


def leer_mono(archivo: wave.Wave_read, muestras: int) -> np.ndarray:
    datos = np.frombuffer(archivo.readframes(muestras), "<i2").astype(np.float32)
    return datos.reshape(-1, archivo.getnchannels()).mean(axis=1) / 32768


def _repartir_en_bandas(frecuencia: int) -> tuple[np.ndarray, int]:
    """Dónde empieza cada banda, más anchas cuanto más agudas, y cuántas son graves."""
    por_hercio = _VENTANA / frecuencia
    limites = np.geomspace(60, 12000, _BANDAS + 1) * por_hercio
    limites = np.unique(np.maximum(1, limites.round().astype(int)))
    return limites, int(np.sum(limites[:-1] < _GRAVES * por_hercio))


def medir_ataques(contexto: ContextoTrabajo, canonico: Path) -> Ataques:
    """Lo que sube el volumen de cada banda de un instante al siguiente."""
    with wave.open(str(canonico), "rb") as archivo:
        frecuencia = archivo.getframerate()
        salto = frecuencia // POR_SEGUNDO
        limites, graves = _repartir_en_bandas(frecuencia)
        ventana = np.hanning(_VENTANA).astype(np.float32)
        total = min(archivo.getnframes(), SEGUNDOS_MAXIMOS * frecuencia) // salto
        # La primera ventana está centrada en el segundo 0.
        resto = np.zeros(_VENTANA // 2, np.float32)
        anterior = None
        subidas = []
        for desde in range(0, total, _DE_UNA_VEZ):
            contexto.comprobar_cancelacion()
            cuantos = min(_DE_UNA_VEZ, total - desde)
            falta = (cuantos - 1) * salto + _VENTANA - len(resto)
            onda = np.concatenate([resto, leer_mono(archivo, max(0, falta))])
            onda = np.pad(onda, (0, max(0, (cuantos - 1) * salto + _VENTANA - len(onda))))
            trozos = np.lib.stride_tricks.sliding_window_view(onda, _VENTANA)[::salto][:cuantos]
            espectro = np.abs(np.fft.rfft(trozos * ventana, axis=1)).astype(np.float32)
            bandas = np.add.reduceat(espectro, limites, axis=1)[:, :-1]
            # El oído nota las proporciones, no las diferencias. En lo grave, menos: así manda
            # el bombo sobre las notas del bajo.
            bandas[:, graves:] = np.log1p(20 * bandas[:, graves:])
            bandas[:, :graves] = np.sqrt(bandas[:, :graves])
            previo = bandas[:1] if anterior is None else anterior
            subidas.append(np.maximum(0, np.diff(bandas, axis=0, prepend=previo)))
            anterior = bandas[-1:]
            resto = onda[cuantos * salto :]
    if not subidas:
        return Ataques(np.zeros(0), np.zeros(0))
    juntas = np.concatenate(subidas)
    todos = juntas.mean(axis=1)
    if np.percentile(todos, 99) < _GOLPE_MINIMO:
        return Ataques(np.zeros(len(todos)), np.zeros(len(todos)))
    return Ataques(_realzar(todos), _realzar(juntas[:, :graves].mean(axis=1)))


def _realzar(ataques: np.ndarray) -> np.ndarray:
    """Quita lo que hay siempre y deja los golpes, midan lo que midan los de alrededor."""

    def media(valores: np.ndarray, segundos: float) -> np.ndarray:
        cuantos = min(len(valores), round(segundos * POR_SEGUNDO))
        return np.convolve(valores, np.ones(cuantos) / cuantos, "same")

    limpios = np.maximum(0, ataques - media(ataques, 0.5))
    volumen = np.sqrt(media(limpios**2, 4))
    if not volumen.max(initial=0):
        return limpios
    return limpios / (volumen + 0.1 * volumen.max())
