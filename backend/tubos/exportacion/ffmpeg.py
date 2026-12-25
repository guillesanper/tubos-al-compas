"""Lo común a las órdenes de FFmpeg que crean un archivo de vídeo o de audio."""

import re
from collections.abc import Callable
from pathlib import Path
from typing import BinaryIO

from tubos.errores import ErrorTubos
from tubos.rutas import buscar_programa
from tubos.trabajos.contexto import ContextoTrabajo

_AVANCE = re.compile(r"(\w+)=(.*)")


def orden_ffmpeg(*argumentos: str | Path) -> list[str | Path]:
    """La orden completa. FFmpeg solo escribe sus errores y, aparte, su avance."""
    return [
        *(buscar_programa("ffmpeg"), "-hide_banner", "-nostdin", "-y", "-v", "error"),
        *("-nostats", "-progress", "pipe:1"),
        *argumentos,
    ]


def ejecutar_ffmpeg(
    contexto: ContextoTrabajo,
    orden: list[str | Path],
    al_avanzar: Callable[[str, int], None],
    fallo_previsto: ErrorTubos,
    al_abrir_entrada: Callable[[BinaryIO], None] | None = None,
) -> None:
    """Ejecuta la orden y llama a `al_avanzar` con cada número de su avance.

    Si FFmpeg termina mal lanza `fallo_previsto` con el motivo añadido a su mensaje.
    """
    avisos: list[str] = []

    def leer(linea: str) -> None:
        campo = _AVANCE.fullmatch(linea)
        if not campo:
            avisos.append(linea)
        elif campo[2].isdecimal():
            al_avanzar(campo[1], int(campo[2]))

    try:
        contexto.ejecutar(orden, leer, al_abrir_entrada)
    except ErrorTubos as fallo:
        if fallo.codigo != "programa_con_error":
            raise
        # La última línea de FFmpeg es de su avance: el motivo está en los avisos.
        motivo = next((aviso for aviso in avisos if aviso.strip()), fallo.mensaje)
        raise ErrorTubos(
            fallo_previsto.codigo, f"{fallo_previsto.mensaje} {motivo}", fallo_previsto.solucion
        ) from fallo
