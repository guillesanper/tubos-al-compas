"""Tareas largas en segundo plano, con progreso y cancelación."""

from tubos.trabajos.contexto import ContextoTrabajo, TrabajoCancelado
from tubos.trabajos.gestor import GestorTrabajos

__all__ = ["ContextoTrabajo", "GestorTrabajos", "TrabajoCancelado"]
