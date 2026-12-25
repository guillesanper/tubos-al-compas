"""Exporta un vídeo de 5 minutos y mide su sincronía, su tiempo y su memoria.

    uv run python herramientas/medida_larga.py
    uv run python herramientas/medida_larga.py --ffmpeg

Tarda varios minutos: no forma parte de las pruebas. Deja el vídeo en build/exportacion.
"""

import argparse
import sys
import tempfile
import time
from contextlib import nullcontext
from fractions import Fraction
from pathlib import Path

from desglose import desglosar
from escena_larga import crear_cancion
from exportacion import ANTICIPACION, DESTINO, analizar_video, compilar_pagina, exportar, unir
from imagenes_de_prueba import NOMBRES, crear_imagen
from memoria import MedidorMemoria
from verificar_sincronia import describir, verificar

_LIMITE_EXPORTAR = 3600
_LIMITE_UNIR = 600


def main() -> int:
    opciones = argparse.ArgumentParser(description="Exporta un vídeo largo y lo mide.")
    opciones.add_argument("--segundos", type=float, default=300)
    opciones.add_argument("--alto", type=int, choices=(720, 1080), default=1080)
    opciones.add_argument("--fps", type=int, choices=(30, 60), default=60)
    opciones.add_argument("--fondo", choices=("oscuro", "blanco"), default="oscuro")
    opciones.add_argument("--imagen", choices=NOMBRES, help="pone una imagen detrás de todo")
    opciones.add_argument(
        "--navegador", action="store_true", help="usa Chrome o Edge en lugar de la ventana"
    )
    opciones.add_argument(
        "--ffmpeg", action="store_true", help="quita WebCodecs para usar el plan B"
    )
    opciones.add_argument(
        "--desglose", action="store_true", help="con --ffmpeg, dice en qué se va el tiempo"
    )
    opciones.add_argument(
        "--memoria-maxima", type=int, default=2000, help="MB a partir de los que se da por fallida"
    )
    elegido = opciones.parse_args()
    if elegido.desglose and not elegido.ffmpeg:
        opciones.error("--desglose solo sirve con --ffmpeg")

    cancion = crear_cancion(elegido.segundos)
    escena = cancion.escena()
    esperados = int((escena.duracion + ANTICIPACION) * elegido.fps + 1e-6) + 1
    print(f"Exportando {esperados} fotogramas a {elegido.alto}p{elegido.fps}…", flush=True)
    pagina = compilar_pagina()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temporal:
        carpeta = Path(temporal) / "exportacion"
        carpeta.mkdir()
        copia = Path(temporal) / "pagina"
        cronometros = desglosar(pagina, copia) if elegido.desglose else nullcontext({})
        with cronometros as desglose, MedidorMemoria() as memoria:
            resultado = exportar(
                copia if elegido.desglose else pagina,
                escena,
                elegido.alto,
                elegido.fps,
                carpeta,
                en_ventana=not elegido.navegador,
                sin_webcodecs=elegido.ffmpeg,
                fondo=elegido.fondo,
                imagen=crear_imagen(elegido.imagen) if elegido.imagen else None,
                limite=_LIMITE_EXPORTAR,
            )
        if not resultado.video:
            print(resultado.informe, file=sys.stderr)
            return 1
        segundos = resultado.informe["segundos"]
        via = resultado.informe["vias"][-1]
        print(f"Vía: {via}. Navegador: {resultado.informe['navegador']}")
        print(f"Crear el vídeo: {segundos:.1f} s, {segundos / esperados * 1000:.1f} ms/fotograma")
        print(f"Pico de memoria al crearlo: {memoria}")
        demasiada = memoria.pico > elegido.memoria_maxima * 1e6
        if demasiada:
            print(f"NO CUMPLE: usa más de {elegido.memoria_maxima} MB")
        if desglose:
            print(f"Milisegundos por fotograma: {desglose}")

        audio = Path(temporal) / "medida.wav"
        cancion.crear_audio(audio)
        DESTINO.mkdir(parents=True, exist_ok=True)
        destino = (DESTINO / f"medida-{elegido.alto}p{elegido.fps}-{via}.mp4").resolve()
        inicio = time.monotonic()
        with MedidorMemoria() as memoria:
            union = unir(
                resultado.video, audio, destino, esperados / elegido.fps, limite=_LIMITE_UNIR
            )
        if union.error:
            print(union.error.mensaje, union.error.solucion, file=sys.stderr)
            return 1
        print(f"Unir el audio: {time.monotonic() - inicio:.1f} s")
        print(f"Pico de memoria al unirlo: {memoria}", flush=True)

    exacto = analizar_video(destino)["tiempos"] == [
        Fraction(n, elegido.fps) for n in range(esperados)
    ]
    print(f"Fotogramas y tiempos: {'exactos' if exacto else 'NO COINCIDEN'}")
    medida = verificar(destino)
    print(describir(medida))
    print(f"Vídeo en {destino} ({destino.stat().st_size / 1e6:.0f} MB)")
    return 0 if exacto and not medida.fallos and not demasiada else 1


if __name__ == "__main__":
    sys.exit(main())
