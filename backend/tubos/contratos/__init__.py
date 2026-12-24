"""Datos que se intercambian con el frontend. Son la fuente de los tipos de TypeScript."""

from tubos.contratos.escena import Cancion, Compas, Escena, Golpe, Pulso, Tubo
from tubos.contratos.modelos import (
    DestinoVideo,
    EleccionDestino,
    ErrorApi,
    EstadoAplicacion,
    EstadoTrabajo,
    ProgramaExterno,
    RecepcionVideo,
    ResultadoComprobacion,
    Trabajo,
    TrabajoIniciado,
    VideoGuardado,
)

__all__ = [
    "Cancion",
    "Compas",
    "DestinoVideo",
    "EleccionDestino",
    "ErrorApi",
    "Escena",
    "EstadoAplicacion",
    "EstadoTrabajo",
    "Golpe",
    "ProgramaExterno",
    "Pulso",
    "RecepcionVideo",
    "ResultadoComprobacion",
    "Trabajo",
    "TrabajoIniciado",
    "Tubo",
    "VideoGuardado",
]
