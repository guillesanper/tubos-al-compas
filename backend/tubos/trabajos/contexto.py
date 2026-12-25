"""Lo que un trabajo puede usar mientras se ejecuta."""

import threading
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import BinaryIO

from tubos.errores import ErrorTubos
from tubos.trabajos.procesos import ejecutar_proceso


class TrabajoCancelado(Exception):
    """El usuario ha cancelado el trabajo."""


class ContextoTrabajo:
    def __init__(
        self,
        carpeta: Path,
        cancelado: threading.Event,
        al_avanzar: Callable[[float, str], None],
    ) -> None:
        self.carpeta = carpeta
        """Carpeta temporal del trabajo. Se borra al terminar, acabe como acabe."""
        self._cancelado = cancelado
        self._al_avanzar = al_avanzar

    def comprobar_cancelacion(self) -> None:
        if self._cancelado.is_set():
            raise TrabajoCancelado

    def avanzar(self, progreso: float, mensaje: str) -> None:
        self.comprobar_cancelacion()
        self._al_avanzar(min(1.0, max(0.0, progreso)), mensaje)

    def ejecutar(
        self,
        orden: Sequence[str | Path],
        al_leer_linea: Callable[[str], None] | None = None,
        al_abrir_entrada: Callable[[BinaryIO], None] | None = None,
        carpeta: Path | None = None,
    ) -> str:
        """Ejecuta un programa externo y devuelve lo que ha escrito.

        `al_abrir_entrada` y `carpeta` funcionan como en `ejecutar_proceso`.
        """
        self.comprobar_cancelacion()
        nombre = Path(orden[0]).stem
        try:
            codigo, salida = ejecutar_proceso(
                orden, self._cancelado, al_leer_linea, al_abrir_entrada, carpeta
            )
        except OSError as fallo:
            raise ErrorTubos(
                "programa_no_arranca",
                f"No se ha podido abrir el programa {nombre}.",
                "Vuelve a instalar la aplicación o ejecuta de nuevo preparar.ps1.",
            ) from fallo
        self.comprobar_cancelacion()
        if codigo != 0:
            detalle = salida.strip().splitlines()[-1:] or ["sin detalles"]
            raise ErrorTubos(
                "programa_con_error",
                f"El programa {nombre} ha terminado con el error {codigo}: {detalle[0]}",
                "Comprueba que el archivo no esté dañado y que quede espacio en el disco.",
            )
        return salida
