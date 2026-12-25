"""Importa canciones como lo hace la aplicación y mide el tiempo y la memoria.

    uv run python herramientas/importacion.py "C:\\ruta de\\mi canción.mp3"
    uv run python herramientas/importacion.py --segundos 600

Sin archivo, crea una canción de esa duración en los cuatro formatos. Termina con error si
alguna no se importa, no dura lo que debe o cambia el original.
"""

import argparse
import hashlib
import math
import subprocess
import sys
import tempfile
import time
import wave
from pathlib import Path

import psutil
from escena_larga import crear_cancion
from memoria import MedidorMemoria
from tubos.audio.importacion import MUESTRAS_POR_SEGUNDO, importar_audio
from tubos.contratos import EstadoTrabajo
from tubos.rutas import buscar_programa
from tubos.servidor import Medios, RegistroArchivos, ServidorLocal
from tubos.trabajos import GestorTrabajos

_SEGUNDOS_DE_LA_BASE = 60
_LIMITE = 600
_FORMATOS = {
    "wav": [],
    "flac": [],
    "mp3": ["-c:a", "libmp3lame", "-b:a", "256k"],
    "ogg": ["-c:a", "libvorbis", "-q:a", "6"],
}


def _resumen(ruta: Path) -> str:
    with ruta.open("rb") as archivo:
        return hashlib.file_digest(archivo, "sha256").hexdigest()


def crear_archivos(carpeta: Path, segundos: float) -> tuple[list[Path], float]:
    """Repite una canción corta, para no tener la larga en memoria. Devuelve su duración."""
    base = carpeta / "base.wav"
    crear_cancion(_SEGUNDOS_DE_LA_BASE).crear_audio(base)
    with wave.open(str(base), "rb") as archivo:
        duracion = archivo.getnframes() / archivo.getframerate()
    veces = math.ceil(segundos / duracion)
    rutas = []
    for extension, opciones in _FORMATOS.items():
        ruta = carpeta / f"canción larga.{extension}"
        orden = [buscar_programa("ffmpeg"), "-v", "error", "-nostdin", "-y"]
        orden += ["-stream_loop", str(veces - 1), "-i", base, *opciones, ruta]
        subprocess.run(orden, check=True, timeout=_LIMITE)
        rutas.append(ruta)
    return rutas, duracion * veces


def medir(ruta: Path, temporales: Path, esperada: float | None) -> bool:
    antes = _resumen(ruta)
    archivos = RegistroArchivos()
    medios = Medios(temporales / "medios", archivos, ServidorLocal(archivos))
    gestor = GestorTrabajos(temporales)
    propia = psutil.Process().memory_full_info().uss
    try:
        with MedidorMemoria() as memoria:
            inicio = time.perf_counter()
            job_id = gestor.iniciar("importacion", lambda c: importar_audio(c, medios, ruta))
            while (trabajo := gestor.consultar(job_id)).estado in (
                EstadoTrabajo.PENDIENTE,
                EstadoTrabajo.EN_CURSO,
            ):
                if time.perf_counter() - inicio > _LIMITE:
                    raise SystemExit(f"{ruta.name}: no ha terminado en {_LIMITE} s")
                time.sleep(0.02)
            tardado = time.perf_counter() - inicio
    finally:
        gestor.cerrar()
    if trabajo.error:
        print(f"{ruta.name}: {trabajo.error.mensaje} {trabajo.error.solucion}")
        return False
    duracion = trabajo.resultado["duracion"]
    igual = _resumen(ruta) == antes == trabajo.resultado["sha256"]
    exacta = esperada is None or abs(duracion - esperada) <= 1 / MUESTRAS_POR_SEGUNDO
    print(
        f"{ruta.name}: dura {duracion:.6f} s, {'como debe' if exacta else 'y NO debería'}. "
        f"Ha tardado {tardado:.1f} s, con un pico de {memoria}, "
        f"de los que {propia / 1e6:.0f} MB ya estaban ocupados. "
        f"El original {'no ha cambiado' if igual else 'HA CAMBIADO'}."
    )
    return igual and exacta


def principal() -> int:
    opciones = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    opciones.add_argument("archivo", type=Path, nargs="*")
    opciones.add_argument("--segundos", type=float, default=600)
    datos = opciones.parse_args()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as nombre:
        carpeta = Path(nombre)
        rutas, esperada = datos.archivo, None
        if not rutas:
            rutas, esperada = crear_archivos(carpeta, datos.segundos)
        # Se miden todos aunque falle alguno.
        bien = [medir(ruta, carpeta / f"sesion-{i}", esperada) for i, ruta in enumerate(rutas)]
    return 0 if all(bien) else 1


if __name__ == "__main__":
    sys.exit(principal())
