"""Dónde guarda el usuario los vídeos, el audio, los proyectos y los archivos MIDI."""

import re
import secrets
import tempfile
import threading
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from tubos.contratos import Destino
from tubos.errores import ErrorTubos


@dataclass(frozen=True)
class ClaseArchivo:
    extension: str
    nombre: str
    """Cómo se llama en los mensajes. Es también el nombre propuesto si no hay título."""
    carpeta: str
    """La de Windows, dentro de la del usuario, en la que se guarda la primera vez."""


VIDEO = ClaseArchivo(".mp4", "vídeo", "Videos")
AUDIO = ClaseArchivo(".wav", "audio", "Music")
PROYECTO = ClaseArchivo(".tubos", "proyecto", "Documents")
MIDI = ClaseArchivo(".mid", "archivo MIDI", "Documents")
# Lo que Windows no admite en el nombre de un archivo.
_PROHIBIDOS = re.compile(r'[<>:"/\\|?*\x00-\x1f]+')
_LARGO_MAXIMO = 100
_TONO = re.compile(r"(?: \([+-]\d+\))?$")

Preguntar = Callable[[Path, str], Path | None]
"""Abre el diálogo del sistema en una carpeta y con un nombre propuesto.

Devuelve la ruta elegida o None si se cierra sin elegir. El diálogo ya ha pedido
permiso para sustituir el archivo si existe.
"""


def proponer_nombre(titulo: str, clase: ClaseArchivo = VIDEO) -> str:
    limpio = _PROHIBIDOS.sub(" ", titulo).strip(" .")
    if len(limpio) > _LARGO_MAXIMO:
        # Se acorta el nombre de la canción, no el tono que lleva detrás.
        tono = _TONO.search(limpio)[0]
        limpio = limpio[: _LARGO_MAXIMO - len(tono)].strip(" .") + tono
    return f"{limpio or clase.nombre[0].upper() + clase.nombre[1:]}{clase.extension}"


def _carpeta_inicial(clase: ClaseArchivo) -> Path:
    propia = Path.home() / clase.carpeta
    return propia if propia.is_dir() else Path.home()


def _con_extension(ruta: Path, clase: ClaseArchivo) -> Path:
    if ruta.suffix.lower() == clase.extension:
        return ruta
    completa = ruta.with_name(ruta.name + clase.extension)
    if completa.exists():
        # El diálogo ha preguntado por el nombre sin extensión, no por este archivo.
        raise ErrorTubos(
            "archivo_ya_existe",
            f"Ya hay un {clase.nombre} llamado «{completa.name}» en esa carpeta.",
            f"Elige otro nombre o escribe «{completa.name}» entero para sustituirlo.",
        )
    return completa


def _comprobar_escritura(ruta: Path) -> None:
    """Es mejor saberlo ahora que después de crear el archivo entero."""
    try:
        with tempfile.TemporaryFile(dir=ruta.parent):
            pass
    except OSError as fallo:
        raise ErrorTubos(
            "carpeta_sin_permiso",
            "No se puede guardar en esa carpeta.",
            "Elige otra, como Documentos.",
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
        self._carpetas: dict[ClaseArchivo, Path] = {}
        self._elegidos: dict[tuple[str, ClaseArchivo], Path] = {}
        self._cerrojo = threading.Lock()

    def elegir(self, titulo: str, clase: ClaseArchivo = VIDEO) -> Destino | None:
        carpeta = self._carpetas.get(clase) or _carpeta_inicial(clase)
        elegida = self._preguntar(carpeta, proponer_nombre(titulo, clase))
        if elegida is None:
            return None
        ruta = _con_extension(elegida.absolute(), clase)
        _comprobar_escritura(ruta)
        identificador = secrets.token_urlsafe(16)
        with self._cerrojo:
            self._carpetas[clase] = ruta.parent
            self._elegidos[identificador, clase] = ruta
        return Destino(id=identificador, ruta=str(ruta))

    def retirar(self, identificador: str, clase: ClaseArchivo = VIDEO) -> Path:
        """Cada elección vale para un solo archivo, de la clase para la que se pidió."""
        with self._cerrojo:
            ruta = self._elegidos.pop((identificador, clase), None)
        if ruta is None:
            raise ErrorTubos(
                "destino_desconocido",
                f"No se sabe dónde guardar el {clase.nombre}.",
                "Vuelve a exportarlo y elige una carpeta.",
            )
        return ruta
