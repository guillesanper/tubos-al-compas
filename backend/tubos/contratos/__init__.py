"""Datos que se intercambian con el frontend. Son la fuente de los tipos de TypeScript."""

from tubos.contratos.escena import Cancion, Compas, Escena, Golpe, Pulso, Tubo
from tubos.contratos.modelos import (
    AudioImportado,
    CodificacionIniciada,
    DestinoVideo,
    EleccionDestino,
    ErrorApi,
    EstadoAplicacion,
    EstadoTrabajo,
    ImportacionIniciada,
    ProgramaExterno,
    RecepcionVideo,
    ResultadoComprobacion,
    Trabajo,
    TrabajoIniciado,
    VideoGuardado,
    VideoRecibido,
)

__all__ = [
    "AudioImportado",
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
    "ImportacionIniciada",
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
