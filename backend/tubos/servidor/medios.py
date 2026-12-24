"""Archivos multimedia creados o recibidos durante la sesión."""

import contextlib
import uuid
from pathlib import Path

from tubos.contratos import RecepcionVideo
from tubos.errores import ErrorTubos
from tubos.servidor.recepciones import Recepcion, RecepcionCerrada
from tubos.servidor.registro import RegistroArchivos
from tubos.servidor.servidor import ServidorLocal


class Medios:
    """Guarda lo que crean los trabajos y el vídeo que envía la interfaz.

    La carpeta temporal de un trabajo se borra cuando termina; esta, al cerrar.
    """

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

    def buscar(self, direccion: str) -> Path:
        """Devuelve el archivo de una dirección que ha dado `publicar`."""
        relativa = direccion.removeprefix(self._servidor.url(""))
        archivo = self._archivos.buscar(relativa) if relativa.startswith("medios/") else None
        if archivo is None:
            raise ErrorTubos(
                "medio_desconocido",
                "Ese audio ya no está disponible.",
                "Reinicia la aplicación y vuelve a abrir la canción.",
            )
        return archivo.ruta

    def abrir_recepcion(self) -> RecepcionVideo:
        """Prepara un archivo vacío para que la interfaz envíe ahí un vídeo."""
        self._carpeta.mkdir(parents=True, exist_ok=True)
        recepcion = Recepcion(self._carpeta / f"{uuid.uuid4().hex}.mp4")
        identificador = self._archivos.registrar_recepcion(recepcion)
        return RecepcionVideo(id=identificador, direccion=self._servidor.url(identificador))

    def completar_recepcion(self, identificador: str, tamano: int) -> Path:
        """Devuelve el vídeo recibido, que ya no admite cambios. Quien lo usa lo borra."""
        recepcion = self._archivos.retirar_recepcion(identificador)
        try:
            if recepcion:
                return recepcion.completar(tamano)
        except RecepcionCerrada:
            pass
        raise ErrorTubos(
            "recepcion_desconocida",
            "Ese vídeo ya no está disponible.",
            "Vuelve a exportarlo.",
        )

    def descartar_recepciones(self) -> None:
        """Borra los vídeos a medio recibir. Se usa al cerrar la aplicación."""
        for recepcion in self._archivos.retirar_recepciones():
            # Si Windows no deja borrar alguno, se borrará con la carpeta de la sesión.
            with contextlib.suppress(OSError):
                recepcion.descartar()
