"""Transporta una canción con cada variante y mide el tiempo, la memoria y el desfase.

    uv run python herramientas/transporte.py "C:\\ruta de\\mi canción.mp3"
    uv run python herramientas/transporte.py --segundos 600 --semitonos -2

Sin archivo, crea una canción de esa duración. Termina con error si alguna variante falla, no
dura lo mismo que la original, se retrasa cada vez más o cambia la original.
"""

import argparse
import hashlib
import sys
import tempfile
import time
import wave
from pathlib import Path

import numpy as np
from importacion import crear_archivos
from memoria import MedidorMemoria
from tubos.audio.almacen import AlmacenAudio
from tubos.audio.importacion import MUESTRAS_POR_SEGUNDO, importar_audio
from tubos.audio.transporte import transportar_audio
from tubos.contratos import EstadoTrabajo, Trabajo, VarianteTransporte
from tubos.servidor import Medios, RegistroArchivos, ServidorLocal
from tubos.trabajos import GestorTrabajos

_LIMITE = 3600
_TROZO = 10
"""Segundos del principio y del final con los que se mide el desfase."""
_DERIVA_MAXIMA = 0.003


def _resumen(ruta: Path) -> str:
    with ruta.open("rb") as archivo:
        return hashlib.file_digest(archivo, "sha256").hexdigest()


def _fuerza(ruta: Path, desde: int, muestras: int) -> np.ndarray:
    """El volumen a lo largo del tiempo. No depende del tono."""
    with wave.open(str(ruta), "rb") as archivo:
        archivo.setpos(desde)
        datos = archivo.readframes(muestras)
    onda = np.frombuffer(datos, "<i2").reshape(-1, 2).mean(axis=1) / 2**15
    ventana = np.ones(480) / 480
    fuerza = np.log(np.sqrt(np.convolve(onda**2, ventana, "same")) + 1e-3)
    return fuerza - fuerza.mean()


def medir_desfase(original: Path, resultado: Path, desde: int, muestras: int) -> float:
    """Segundos que va el resultado por detrás del original en ese trozo."""
    antes, despues = (_fuerza(ruta, desde, muestras) for ruta in (original, resultado))
    puntos = 1 << (2 * muestras).bit_length()
    producto = np.fft.rfft(despues, puntos) * np.conj(np.fft.rfft(antes, puntos))
    parecido = np.roll(np.fft.irfft(producto, puntos), puntos // 2)
    # Hasta un cuarto de segundo: más lejos solo se encontraría otro compás parecido.
    margen = MUESTRAS_POR_SEGUNDO // 4
    centro = parecido[puntos // 2 - margen : puntos // 2 + margen]
    return (int(np.argmax(centro)) - margen) / MUESTRAS_POR_SEGUNDO


def _esperar(gestor: GestorTrabajos, job_id: str) -> Trabajo:
    fin = time.monotonic() + _LIMITE
    while (trabajo := gestor.consultar(job_id)).estado in (
        EstadoTrabajo.PENDIENTE,
        EstadoTrabajo.EN_CURSO,
    ):
        if time.monotonic() > fin:
            raise SystemExit(f"No ha terminado en {_LIMITE} s")
        time.sleep(0.02)
    if trabajo.error:
        raise SystemExit(f"{trabajo.error.mensaje} {trabajo.error.solucion}")
    return trabajo


def medir(origen: Path, semitonos: int, carpeta: Path) -> bool:
    archivos = RegistroArchivos()
    medios = Medios(carpeta / "medios", archivos, ServidorLocal(archivos))
    almacen = AlmacenAudio(medios)
    gestor = GestorTrabajos(carpeta)
    antes = _resumen(origen)
    bien = True
    try:
        importar = gestor.iniciar(
            "importacion",
            lambda contexto: almacen.guardar_cancion(importar_audio(contexto, medios, origen)),
        )
        cancion = _esperar(gestor, importar).resultado
        canonico = medios.buscar(cancion["audio"])
        total = round(cancion["duracion"] * MUESTRAS_POR_SEGUNDO)
        trozo = min(total, _TROZO * MUESTRAS_POR_SEGUNDO)
        print(f"{origen.name}: {cancion['duracion']:.1f} s, a {semitonos:+d} semitonos")
        for variante in VarianteTransporte:
            with MedidorMemoria() as memoria:
                inicio = time.perf_counter()
                transportar = gestor.iniciar(
                    "transporte",
                    lambda contexto, variante=variante: transportar_audio(
                        contexto, almacen, cancion["audio"], semitonos, variante
                    ),
                )
                resultado = _esperar(gestor, transportar).resultado
                tardado = time.perf_counter() - inicio
            ruta = medios.buscar(resultado["audio"])
            with wave.open(str(ruta), "rb") as archivo:
                sobran = archivo.getnframes() - total
            principio = medir_desfase(canonico, ruta, 0, trozo)
            final = medir_desfase(canonico, ruta, total - trozo, trozo)
            print(
                f"  {variante}: {tardado:.1f} s ({tardado / cancion['duracion'] * 60:.1f} por "
                f"minuto), pico de {memoria}, {sobran} muestras de más, desfase de "
                f"{principio * 1000:+.1f} ms al principio y {final * 1000:+.1f} al final",
                flush=True,
            )
            bien = bien and sobran == 0 and abs(final - principio) < _DERIVA_MAXIMA
    finally:
        gestor.cerrar()
    igual = _resumen(origen) == antes == cancion["sha256"]
    print(f"  El original {'no ha cambiado' if igual else 'HA CAMBIADO'}.")
    return bien and igual


def principal() -> int:
    opciones = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    opciones.add_argument("archivo", type=Path, nargs="?")
    opciones.add_argument("--segundos", type=float, default=600)
    opciones.add_argument("--semitonos", type=int, default=2)
    datos = opciones.parse_args()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as nombre:
        carpeta = Path(nombre)
        origen = datos.archivo or crear_archivos(carpeta, datos.segundos)[0][0]
        return 0 if medir(origen, datos.semitonos, carpeta / "sesion") else 1


if __name__ == "__main__":
    sys.exit(principal())
