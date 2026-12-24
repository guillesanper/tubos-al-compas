"""Trabajo que comprueba los programas externos."""

import re

from tubos.contratos import ProgramaExterno, ResultadoComprobacion
from tubos.rutas import buscar_programa
from tubos.trabajos.contexto import ContextoTrabajo

_PROGRAMAS = {"ffmpeg": "-version", "rubberband": "--version"}


def _version(salida: str) -> str:
    encontrada = re.search(r"\d+(?:\.\d+)+", salida)
    return encontrada.group() if encontrada else "desconocida"


def comprobar_programas(contexto: ContextoTrabajo) -> ResultadoComprobacion:
    programas = []
    for numero, (nombre, opcion) in enumerate(_PROGRAMAS.items()):
        contexto.avanzar(numero / len(_PROGRAMAS), f"Comprobando {nombre}")
        salida = contexto.ejecutar([buscar_programa(nombre), opcion])
        programas.append(ProgramaExterno(nombre=nombre, version=_version(salida)))
    return ResultadoComprobacion(programas=programas)
