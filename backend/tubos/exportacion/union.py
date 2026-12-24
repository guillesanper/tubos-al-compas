"""Unión del vídeo y el audio en el MP4 final."""

import contextlib
import math
import re
import time
import uuid
from pathlib import Path

from tubos.contratos import VideoGuardado
from tubos.errores import ErrorTubos
from tubos.exportacion.destinos import archivo_en_uso
from tubos.rutas import buscar_programa
from tubos.trabajos.contexto import ContextoTrabajo

MUESTRAS_POR_SEGUNDO = 48_000
# Siempre en estéreo: con un solo canal a 192 kb/s, FFmpeg 9.1 se queda bloqueado para
# siempre al codificar un silencio, y aquí siempre hay uno al principio.
_AUDIO = ("-c:a", "aac", "-ac", "2", "-b:a", "192k")
_AVANCE = re.compile(r"(\w+)=(.*)")


def _orden(video: Path, audio: Path, anticipacion: float, salida: Path) -> list[str | Path]:
    # El vídeo empieza en t = -anticipacion y el audio en t = 0. El silencio se
    # cuenta en muestras y se graba: así no depende de cada reproductor.
    retraso = round(anticipacion * MUESTRAS_POR_SEGUNDO)
    return [
        *(buscar_programa("ffmpeg"), "-hide_banner", "-nostdin", "-y", "-v", "error"),
        *("-nostats", "-progress", "pipe:1"),
        *("-i", video, "-i", audio, "-map", "0:v:0", "-map", "1:a:0"),
        *("-c:v", "copy", *_AUDIO),
        *("-af", f"aresample={MUESTRAS_POR_SEGUNDO},adelay={retraso}S:all=1"),
        # Sin -shortest: el vídeo dura hasta un fotograma más que el audio.
        *("-movflags", "+faststart", "-f", "mp4", salida),
    ]


def _borrar(ruta: Path) -> None:
    """En Windows, el antivirus puede retener un momento un archivo recién escrito."""
    for _ in range(10):
        with contextlib.suppress(OSError):
            ruta.unlink(missing_ok=True)
            return
        time.sleep(0.1)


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

    `duracion` es la del vídeo y solo sirve para el progreso. Hasta el final se
    escribe con otro nombre, en la misma carpeta que `destino`: así el cambio de
    nombre es inmediato y un fallo no toca el archivo que hubiera antes.
    """
    if not (math.isfinite(anticipacion) and anticipacion >= 0):
        raise ValueError(f"Anticipación imposible: {anticipacion}")
    mensaje = "Añadiendo el audio"
    contexto.avanzar(0, mensaje)
    avisos: list[str] = []

    def leer(linea: str) -> None:
        campo = _AVANCE.fullmatch(linea)
        if not campo:
            avisos.append(linea)
        elif campo[1] == "out_time_us" and campo[2].isdecimal() and duracion > 0:
            contexto.avanzar(int(campo[2]) / 1e6 / duracion, mensaje)

    parcial = destino.with_name(f".tubos-{uuid.uuid4().hex}.parcial")
    try:
        try:
            contexto.ejecutar(_orden(video, audio, anticipacion, parcial), leer)
        except ErrorTubos as fallo:
            if fallo.codigo != "programa_con_error":
                raise
            # La última línea de FFmpeg es de su progreso: el motivo está en los avisos.
            motivo = next((aviso for aviso in avisos if aviso.strip()), fallo.mensaje)
            raise ErrorTubos(
                "union_fallida",
                f"No se ha podido crear el archivo final. {motivo}",
                "Comprueba que la carpeta elegida sigue disponible y que queda espacio "
                "en el disco, y vuelve a exportarlo.",
            ) from fallo
        tamano = parcial.stat().st_size
        try:
            parcial.replace(destino)
        except OSError as fallo:
            raise archivo_en_uso(destino) from fallo
    finally:
        _borrar(parcial)
    # Desde aquí el vídeo ya está guardado: no se vuelve a mirar la cancelación.
    return VideoGuardado(ruta=str(destino), tamano=tamano)
