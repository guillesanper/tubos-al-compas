"""Forma de onda de una canción, reducida para dibujarla.

De cada tramo de 5 ms se guardan el valor mínimo y el máximo: basta para ver los golpes al
acercarse, y 10 minutos ocupan 240 kB.
"""

import wave
from pathlib import Path

import numpy as np

from tubos.contratos import Onda
from tubos.servidor import Medios
from tubos.trabajos.contexto import ContextoTrabajo

TRAMOS_POR_SEGUNDO = 200
_TRAMOS_DE_UNA_VEZ = 4096


def crear_onda(contexto: ContextoTrabajo, medios: Medios, canonico: Path) -> Onda:
    destino = contexto.carpeta / "cancion.onda"
    with wave.open(str(canonico), "rb") as archivo, destino.open("wb") as salida:
        muestras = archivo.getframerate() // TRAMOS_POR_SEGUNDO
        por_tramo = muestras * archivo.getnchannels()
        while datos := archivo.readframes(muestras * _TRAMOS_DE_UNA_VEZ):
            contexto.comprobar_cancelacion()
            valores = np.frombuffer(datos, "<i2")
            # El último tramo se completa repitiendo su última muestra.
            valores = np.pad(valores, (0, -len(valores) % por_tramo), mode="edge")
            tramos = valores.reshape(-1, por_tramo)
            extremos = np.stack([tramos.min(axis=1), tramos.max(axis=1)], axis=1)
            salida.write((extremos >> 8).astype("i1").tobytes())
    return Onda(direccion=medios.publicar(destino), tramos_por_segundo=TRAMOS_POR_SEGUNDO)
