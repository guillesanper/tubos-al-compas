"""Archivos que la interfaz envía al servidor por trozos."""

import re
import threading
from pathlib import Path

from tubos.errores import ErrorTubos

_TROZO = re.compile(r"bytes (\d{1,15})-(\d{1,15})/\*", re.ASCII)


class TrozoMalSituado(Exception):
    """El trozo dejaría un hueco: antes se ha perdido otro."""


class RecepcionCerrada(Exception):
    """El archivo ya se ha completado o descartado."""


def interpretar_trozo(cabecera: str | None, longitud: int) -> int | None:
    """Devuelve la posición del trozo, o None si la cabecera Content-Range no es válida."""
    encontrado = _TROZO.fullmatch(cabecera) if cabecera else None
    if not encontrado:
        return None
    primero, ultimo = map(int, encontrado.groups())
    return primero if longitud > 0 and ultimo - primero + 1 == longitud else None


class Recepcion:
    """Un archivo que se está recibiendo.

    Los trozos pueden volver sobre lo ya escrito, porque la cabecera de un MP4 se
    corrige al final, pero no dejar huecos. El archivo solo se abre mientras se
    escribe: así Windows permite borrarlo en cualquier momento. Si ya existe, se
    da por recibido lo que contiene.
    """

    def __init__(self, ruta: Path) -> None:
        ruta.touch()
        self._ruta = ruta
        self._tamano = ruta.stat().st_size
        self._cerrada = False
        self._cerrojo = threading.Lock()

    def escribir(self, posicion: int, datos: bytes) -> None:
        with self._cerrojo:
            if self._cerrada:
                raise RecepcionCerrada
            if posicion > self._tamano:
                raise TrozoMalSituado
            with self._ruta.open("r+b") as archivo:
                archivo.seek(posicion)
                archivo.write(datos)
            self._tamano = max(self._tamano, posicion + len(datos))

    def completar(self, tamano: int) -> Path:
        """Cierra la recepción y devuelve el archivo. Si no ha llegado entero, lo borra."""
        with self._cerrojo:
            if self._cerrada:
                raise RecepcionCerrada
            self._cerrada = True
            if self._tamano == tamano:
                return self._ruta
            self._ruta.unlink(missing_ok=True)
        raise ErrorTubos(
            "video_incompleto",
            "El vídeo no ha llegado entero.",
            "Vuelve a exportarlo. Si se repite, reinicia la aplicación.",
        )

    def descartar(self) -> None:
        """Borra lo recibido. Si hay un trozo a medio escribir, espera a que acabe."""
        with self._cerrojo:
            if not self._cerrada:
                self._cerrada = True
                self._ruta.unlink(missing_ok=True)
