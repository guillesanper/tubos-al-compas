"""Datos que se intercambian con el frontend. Son la fuente de los tipos de TypeScript."""

from tubos.contratos.escena import Cancion, Compas, Escena, Golpe, Pulso, Tubo
from tubos.contratos.modelos import (
    CodificacionIniciada,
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
    VideoRecibido,
)

__all__ = [
    "Cancion",
    "CodificacionIniciada",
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
    "VideoRecibido",
]
