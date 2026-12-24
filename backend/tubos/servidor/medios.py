"""Archivos multimedia creados durante la sesión."""

import uuid
from pathlib import Path

from tubos.servidor.registro import RegistroArchivos
from tubos.servidor.servidor import ServidorLocal


class Medios:
    """Guarda lo que crean los trabajos, cuya carpeta temporal se borra al terminar."""

    def __init__(self, carpeta: Path, archivos: RegistroArchivos, servidor: ServidorLocal) -> None:
        self._carpeta = carpeta
        self._archivos = archivos
        self._servidor = servidor

    def publicar(self, ruta: Path) -> str:
        """Mueve el archivo a la carpeta de medios y devuelve su dirección completa."""
        self._carpeta.mkdir(parents=True, exist_ok=True)
        destino = self._carpeta / f"{uuid.uuid4().hex}{ruta.suffix}"
        ruta.replace(destino)
        return self._servidor.url(self._archivos.registrar(destino))
