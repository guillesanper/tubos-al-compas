"""Datos que se intercambian con el frontend. Son la fuente de los tipos de TypeScript."""

from tubos.contratos.escena import Compas, Escena, Golpe, Pulso, Tubo
from tubos.contratos.modelos import (
    ErrorApi,
    EstadoAplicacion,
    EstadoTrabajo,
    ProgramaExterno,
    ResultadoComprobacion,
    Trabajo,
    TrabajoIniciado,
)

__all__ = [
    "Compas",
    "ErrorApi",
    "Escena",
    "EstadoAplicacion",
    "EstadoTrabajo",
    "Golpe",
    "ProgramaExterno",
    "Pulso",
    "ResultadoComprobacion",
    "Trabajo",
    "TrabajoIniciado",
    "Tubo",
]
