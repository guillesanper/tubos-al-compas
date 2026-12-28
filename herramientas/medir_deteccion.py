"""Mide si se acierta el tempo de las canciones.

    uv run python herramientas/medir_deteccion.py
    uv run python herramientas/medir_deteccion.py "mi canción.mp3"

Sin archivos usa canciones inventadas, de las que se sabe la respuesta. Con archivos dice lo que
encuentra en cada uno: hay que comprobarlo de oído.
"""

import argparse
import tempfile
import threading
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from functools import partial
from pathlib import Path

import numpy as np
from canciones_con_ritmo import ESTILOS, Cancion, crear
from tubos.audio.deteccion import detectar_ritmo
from tubos.audio.importacion import _decodificar, _leer_cabecera
from tubos.contratos import Deteccion, Ritmo
from tubos.musica.compases import TipoCompas
from tubos.trabajos.contexto import ContextoTrabajo

TEMPOS = (62, 71.5, 84, 97.3, 108, 120, 133.7, 150, 172)
CUATRO = TipoCompas(4, 4)
CAMBIOS = {
    "fijo": lambda parte: 1,
    "acelera": lambda parte: 1 + 0.06 * parte,
    "respira": lambda parte: 1 + 0.03 * np.sin(2 * np.pi * 3 * parte),
}


@dataclass(frozen=True)
class Acierto:
    tempo: str
    """«exacto», «doble», «mitad», «otro» o por qué no se ha encontrado."""
    peor: float = 0
    """Lo más que se separa un pulso del suyo, en segundos."""
    compas_1: bool = False


def _contexto(carpeta: Path) -> ContextoTrabajo:
    return ContextoTrabajo(carpeta, threading.Event(), lambda *_: None)


def detectar(ruta: Path, compas: TipoCompas = CUATRO) -> tuple[Ritmo | None, Deteccion]:
    return detectar_ritmo(_contexto(ruta.parent), ruta, compas)


def comparar(cancion: Cancion, ritmo: Ritmo | None, deteccion: Deteccion) -> Acierto:
    if ritmo is None:
        return Acierto(deteccion.value)
    propio = 60 / float(np.diff(cancion.pulsos).mean())
    veces = ritmo.negras_por_minuto / propio
    nombres = {1: "exacto", 2: "doble", 0.5: "mitad"}
    cual = min(nombres, key=lambda n: abs(np.log(veces / n)))
    if abs(veces / cual - 1) > 0.01:
        return Acierto("otro")
    periodo = 60 / ritmo.negras_por_minuto
    # En la rejilla más fina de las dos. Con el doble de tempo no se puede fallar por medio pulso.
    paso = periodo if cual >= 1 else periodo / 2
    lejos = (cancion.pulsos - ritmo.compas_1 + paso / 2) % paso - paso / 2
    pulso = np.argmin(np.abs(cancion.pulsos - ritmo.compas_1))
    return Acierto(nombres[cual], float(np.abs(lejos).max()), pulso % cancion.por_compas == 0)


def _probar(cambio: str, segundos: float, caso: tuple[str, float, int]) -> Acierto:
    cancion = crear(*caso[:2], segundos, caso[2], CAMBIOS[cambio])
    with tempfile.TemporaryDirectory() as carpeta:
        ruta = cancion.guardar(Path(carpeta) / "cancion.wav")
        return comparar(cancion, *detectar(ruta, TipoCompas(cancion.por_compas, 4)))


def _inventadas(segundos: float, semillas: int, cambios: list[str]) -> None:
    for cambio in cambios:
        casos = [(e, t, s) for e in ESTILOS for t in TEMPOS for s in range(semillas)]
        with ProcessPoolExecutor() as procesos:
            aciertos = list(procesos.map(partial(_probar, cambio, segundos), casos))
        print(f"\nTempo {cambio}: {dict(Counter(a.tempo for a in aciertos))}")
        for estilo in ESTILOS:
            suyos = [a for a, caso in zip(aciertos, casos, strict=True) if caso[0] == estilo]
            fila = "  ".join(f"{a.tempo[:6]:>6}" for a in suyos[:: max(1, semillas)])
            buenos = [a for a in suyos if a.tempo == "exacto"]
            peor = max((a.peor for a in buenos), default=0) * 1000
            primeros = sum(a.compas_1 for a in buenos)
            print(
                f"{estilo:>12}: {fila}  peor pulso {peor:4.0f} ms, "
                f"compás 1 bien en {primeros} de {len(buenos)}"
            )


def _archivo(ruta: Path) -> None:
    with tempfile.TemporaryDirectory() as carpeta:
        canonico = Path(carpeta) / "cancion.wav"
        _decodificar(_contexto(Path(carpeta)), ruta, _leer_cabecera(ruta), canonico)
        inicio = time.perf_counter()
        ritmo, deteccion = detectar(canonico)
        tardado = time.perf_counter() - inicio
    print(f"{ruta.name}: {deteccion.value} en {tardado:.1f} s. {ritmo or ''}")


def principal() -> None:
    opciones = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    opciones.add_argument("archivos", type=Path, nargs="*")
    opciones.add_argument("--segundos", type=float, default=60)
    opciones.add_argument("--semillas", type=int, default=1)
    opciones.add_argument("--cambios", nargs="+", choices=CAMBIOS, default=list(CAMBIOS))
    datos = opciones.parse_args()
    for ruta in datos.archivos:
        _archivo(ruta)
    if not datos.archivos:
        _inventadas(datos.segundos, datos.semillas, datos.cambios)


if __name__ == "__main__":
    principal()
