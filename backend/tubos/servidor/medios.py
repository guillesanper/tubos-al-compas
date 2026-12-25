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
        self._por_borrar: list[Path] = []

    def publicar(self, ruta: Path) -> str:
        """Mueve el archivo a la carpeta de medios y devuelve su dirección completa."""
        return self._servidor.url(self._archivos.registrar(self.guardar(ruta)))

    def guardar(self, ruta: Path) -> Path:
        """Mueve el archivo a la carpeta de medios, sin que la interfaz pueda pedirlo."""
        destino = self._ruta_nueva(ruta.suffix)
        ruta.replace(destino)
        return destino

    def retirar(self, direccion: str) -> None:
        """Deja de entregar un archivo publicado y lo borra."""
        ruta = self.buscar(direccion)
        self._archivos.retirar(self._relativa(direccion))
        self.borrar(ruta)

    def borrar(self, ruta: Path) -> None:
        """Borra un archivo de la carpeta en cuanto se pueda."""
        self._por_borrar.append(ruta)
        self.borrar_retirados()

    def borrar_retirados(self) -> None:
        """Windows no deja borrar un archivo que se está descargando: se intenta otra vez."""
        for ruta in list(self._por_borrar):
            with contextlib.suppress(OSError):
                ruta.unlink(missing_ok=True)
                self._por_borrar.remove(ruta)

    def buscar(self, direccion: str) -> Path:
        """Devuelve el archivo de una dirección que ha dado `publicar`."""
        relativa = self._relativa(direccion)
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

    def _relativa(self, direccion: str) -> str:
        return direccion.removeprefix(self._servidor.url(""))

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
