"""Archivos multimedia creados o recibidos durante la sesión."""

import contextlib
import uuid
from pathlib import Path

from tubos.contratos import RecepcionVideo, VideoRecibido
from tubos.errores import ErrorTubos
from tubos.servidor.entradas import EntradaFotogramas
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
        destino = self._ruta_nueva(ruta.suffix)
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
        return self._registrar(self._ruta_nueva(".mp4"))

    def recibir(self, video: Path) -> VideoRecibido:
        """Se queda con un vídeo ya terminado, como si lo hubiera enviado la interfaz."""
        tamano = video.stat().st_size
        ruta = self._ruta_nueva(".mp4")
        video.replace(ruta)
        recepcion = self._registrar(ruta)
        return VideoRecibido(id=recepcion.id, direccion=recepcion.direccion, tamano=tamano)

    def abrir_entrada(self, entrada: EntradaFotogramas) -> str:
        """Devuelve la dirección completa a la que se envían los fotogramas."""
        return self._servidor.url(self._archivos.registrar_entrada(entrada))

    def cerrar_entrada(self, direccion: str, entrada: EntradaFotogramas) -> None:
        self._archivos.retirar_entrada(direccion.removeprefix(self._servidor.url("")))
        entrada.cerrar()

    def _ruta_nueva(self, extension: str) -> Path:
        self._carpeta.mkdir(parents=True, exist_ok=True)
        return self._carpeta / f"{uuid.uuid4().hex}{extension}"

    def _registrar(self, ruta: Path) -> RecepcionVideo:
        identificador = self._archivos.registrar_recepcion(Recepcion(ruta))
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
