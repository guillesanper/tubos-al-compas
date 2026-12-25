"""Unión del vídeo y el audio en el MP4 final."""

import math
from pathlib import Path

from tubos.contratos import VideoGuardado
from tubos.errores import ErrorTubos
from tubos.exportacion.ffmpeg import ejecutar_ffmpeg, orden_ffmpeg
from tubos.exportacion.parcial import escribir_aparte
from tubos.trabajos.contexto import ContextoTrabajo

MUESTRAS_POR_SEGUNDO = 48_000
# Siempre en estéreo: con un solo canal a 192 kb/s, FFmpeg 9.1 se queda bloqueado para
# siempre al codificar un silencio, y aquí siempre hay uno al principio.
_AUDIO = ("-c:a", "aac", "-ac", "2", "-b:a", "192k")
_FALLO = ErrorTubos(
    "union_fallida",
    "No se ha podido crear el archivo final.",
    "Comprueba que la carpeta elegida sigue disponible y que queda espacio "
    "en el disco, y vuelve a exportarlo.",
)


def _orden(video: Path, audio: Path, anticipacion: float, salida: Path) -> list[str | Path]:
    # El vídeo empieza en t = -anticipacion y el audio en t = 0. El silencio se
    # cuenta en muestras y se graba: así no depende de cada reproductor.
    retraso = round(anticipacion * MUESTRAS_POR_SEGUNDO)
    return orden_ffmpeg(
        *("-i", video, "-i", audio, "-map", "0:v:0", "-map", "1:a:0"),
        *("-c:v", "copy", *_AUDIO),
        *("-af", f"aresample={MUESTRAS_POR_SEGUNDO},adelay={retraso}S:all=1"),
        # Sin -shortest: el vídeo dura hasta un fotograma más que el audio.
        *("-movflags", "+faststart", "-f", "mp4", salida),
    )


def unir_video(
    contexto: ContextoTrabajo,
    video: Path,
    audio: Path,
    *,
    anticipacion: float,
    duracion: float,
    destino: Path,
) -> VideoGuardado:
    """Une el vídeo, sin recodificarlo, con el audio retrasado `anticipacion` segundos.

    `duracion` es la del vídeo y solo sirve para el progreso.
    """
    if not (math.isfinite(anticipacion) and anticipacion >= 0):
        raise ValueError(f"Anticipación imposible: {anticipacion}")
    mensaje = "Añadiendo el audio"
    contexto.avanzar(0, mensaje)

    def avanzar(campo: str, valor: int) -> None:
        if campo == "out_time_us" and duracion > 0:
            contexto.avanzar(valor / 1e6 / duracion, mensaje)

    with escribir_aparte(destino) as parcial:
        ejecutar_ffmpeg(contexto, _orden(video, audio, anticipacion, parcial), avanzar, _FALLO)
        tamano = parcial.stat().st_size
    # Desde aquí el vídeo ya está guardado: no se vuelve a mirar la cancelación.
    return VideoGuardado(ruta=str(destino), tamano=tamano)
