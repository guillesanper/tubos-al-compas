"""Lista cerrada de archivos que el servidor puede entregar o recibir."""

import secrets
import threading
from dataclasses import dataclass
from pathlib import Path

from tubos.servidor.entradas import EntradaFotogramas
from tubos.servidor.recepciones import Recepcion

# Tabla propia: en Windows, el módulo mimetypes lee el registro del sistema y
# puede devolver un tipo incorrecto para .js, con lo que la interfaz no carga.
_TIPOS = {
    ".html": "text/html; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".json": "application/json",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".ico": "image/x-icon",
    ".woff": "font/woff",
    ".woff2": "font/woff2",
    ".wasm": "application/wasm",
    ".wav": "audio/wav",
    ".mp3": "audio/mpeg",
    ".flac": "audio/flac",
    ".ogg": "audio/ogg",
    ".m4a": "audio/mp4",
    ".mp4": "video/mp4",
}


@dataclass(frozen=True)
class Archivo:
    ruta: Path
    tipo: str


def _archivo(ruta: Path) -> Archivo:
    return Archivo(ruta, _TIPOS.get(ruta.suffix.lower(), "application/octet-stream"))


class RegistroArchivos:
    """Asocia cada dirección con un archivo concreto.

    Las direcciones se buscan en un diccionario y nunca se convierten en rutas
    de disco, así que no es posible salir de lo registrado con «..».
    """

    def __init__(self) -> None:
        self._archivos: dict[str, Archivo] = {}
        self._recepciones: dict[str, Recepcion] = {}
        self._entradas: dict[str, EntradaFotogramas] = {}
        self._cerrojo = threading.Lock()

    def registrar_carpeta(self, prefijo: str, carpeta: Path) -> None:
        """Registra los archivos que hay ahora en la carpeta, no los futuros."""
        nuevos = {
            f"{prefijo}/{ruta.relative_to(carpeta).as_posix()}": _archivo(ruta.resolve())
            for ruta in carpeta.rglob("*")
            if ruta.is_file()
        }
        with self._cerrojo:
            self._archivos.update(nuevos)

    def registrar(self, ruta: Path) -> str:
        """Registra un archivo multimedia y devuelve su dirección relativa."""
        direccion = f"medios/{secrets.token_urlsafe(16)}"
        with self._cerrojo:
            self._archivos[direccion] = _archivo(ruta.resolve(strict=True))
        return direccion

    def retirar(self, direccion: str) -> None:
        with self._cerrojo:
            self._archivos.pop(direccion, None)

    def buscar(self, direccion: str) -> Archivo | None:
        with self._cerrojo:
            return self._archivos.get(direccion)

    def registrar_recepcion(self, recepcion: Recepcion) -> str:
        """Permite escribir en la recepción y devuelve su dirección relativa."""
        direccion = f"recepciones/{secrets.token_urlsafe(16)}"
        with self._cerrojo:
            self._recepciones[direccion] = recepcion
        return direccion

    def registrar_entrada(self, entrada: EntradaFotogramas) -> str:
        """Permite enviar fotogramas a la entrada y devuelve su dirección relativa."""
        direccion = f"entradas/{secrets.token_urlsafe(16)}"
        with self._cerrojo:
            self._entradas[direccion] = entrada
        return direccion

    def retirar_entrada(self, direccion: str) -> None:
        with self._cerrojo:
            self._entradas.pop(direccion, None)

    def buscar_escribible(self, direccion: str) -> Recepcion | EntradaFotogramas | None:
        with self._cerrojo:
            return self._recepciones.get(direccion) or self._entradas.get(direccion)

    def retirar_recepcion(self, direccion: str) -> Recepcion | None:
        with self._cerrojo:
            return self._recepciones.pop(direccion, None)

    def retirar_recepciones(self) -> list[Recepcion]:
        with self._cerrojo:
            retiradas = list(self._recepciones.values())
            self._recepciones.clear()
        return retiradas
