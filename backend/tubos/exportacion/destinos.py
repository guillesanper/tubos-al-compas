"""Dónde guarda el usuario los vídeos."""

import re
import secrets
import tempfile
import threading
from collections.abc import Callable
from pathlib import Path

from tubos.contratos import DestinoVideo
from tubos.errores import ErrorTubos

EXTENSION = ".mp4"
# Lo que Windows no admite en el nombre de un archivo.
_PROHIBIDOS = re.compile(r'[<>:"/\\|?*\x00-\x1f]+')
_LARGO_MAXIMO = 100

Preguntar = Callable[[Path, str], Path | None]
"""Abre el diálogo del sistema en una carpeta y con un nombre propuesto.

Devuelve la ruta elegida o None si se cierra sin elegir. El diálogo ya ha pedido
permiso para sustituir el archivo si existe.
"""


def proponer_nombre(titulo: str) -> str:
    limpio = _PROHIBIDOS.sub(" ", titulo)[:_LARGO_MAXIMO].strip(" .")
    return f"{limpio or 'Vídeo'}{EXTENSION}"


def _carpeta_de_videos() -> Path:
    videos = Path.home() / "Videos"
    return videos if videos.is_dir() else Path.home()


def _con_extension(ruta: Path) -> Path:
    if ruta.suffix.lower() == EXTENSION:
        return ruta
    completa = ruta.with_name(ruta.name + EXTENSION)
    if completa.exists():
        # El diálogo ha preguntado por el nombre sin extensión, no por este archivo.
        raise ErrorTubos(
            "video_ya_existe",
            f"Ya hay un vídeo llamado «{completa.name}» en esa carpeta.",
            f"Elige otro nombre o escribe «{completa.name}» entero para sustituirlo.",
        )
    return completa


def _comprobar_escritura(ruta: Path) -> None:
    """Es mejor saberlo ahora que después de crear todo el vídeo."""
    try:
        with tempfile.TemporaryFile(dir=ruta.parent):
            pass
    except OSError as fallo:
        raise ErrorTubos(
            "carpeta_sin_permiso",
            "No se puede guardar en esa carpeta.",
            "Elige otra, como Vídeos o Documentos.",
        ) from fallo
    if not ruta.exists():
        return
    try:
        # En Windows falla si otro programa tiene abierto el archivo.
        with ruta.open("r+b"):
            pass
    except OSError as fallo:
        raise archivo_en_uso(ruta) from fallo


def archivo_en_uso(ruta: Path) -> ErrorTubos:
    return ErrorTubos(
        "video_en_uso",
        f"No se puede sustituir «{ruta.name}».",
        "Ciérralo si lo tienes abierto en otro programa, o elige otro nombre.",
    )


class Destinos:
    """Recuerda lo que elige el usuario.

    La interfaz solo recibe un identificador: no puede pedir que se escriba en
    una ruta que no haya salido del diálogo.
    """

    def __init__(self, preguntar: Preguntar) -> None:
        self._preguntar = preguntar
        self._carpeta: Path | None = None
        self._elegidos: dict[str, Path] = {}
        self._cerrojo = threading.Lock()

    def elegir(self, titulo: str) -> DestinoVideo | None:
        elegida = self._preguntar(self._carpeta or _carpeta_de_videos(), proponer_nombre(titulo))
        if elegida is None:
            return None
        ruta = _con_extension(elegida.absolute())
        _comprobar_escritura(ruta)
        identificador = secrets.token_urlsafe(16)
        with self._cerrojo:
            self._carpeta = ruta.parent
            self._elegidos[identificador] = ruta
        return DestinoVideo(id=identificador, ruta=str(ruta))

    def retirar(self, identificador: str) -> Path:
        """Cada elección vale para un solo vídeo."""
        with self._cerrojo:
            ruta = self._elegidos.pop(identificador, None)
        if ruta is None:
            raise ErrorTubos(
                "destino_desconocido",
                "No se sabe dónde guardar el vídeo.",
                "Vuelve a exportarlo y elige una carpeta.",
            )
        return ruta
