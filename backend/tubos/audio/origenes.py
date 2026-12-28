"""Qué canción, qué proyecto, qué archivo MIDI o qué imagen elige el usuario."""

import secrets
from collections.abc import Callable
from pathlib import Path

from tubos.contratos import CancionElegida
from tubos.errores import ErrorTubos

FILTRO = "Canciones (*.mp3;*.wav;*.flac;*.ogg)"
FILTRO_PROYECTO = "Proyectos de Tubos al compás (*.tubos)"
FILTRO_MIDI = "Archivos MIDI (*.mid;*.midi)"
FILTRO_IMAGEN = "Imágenes (*.png;*.jpg;*.jpeg;*.webp)"

PreguntarOrigen = Callable[[Path], Path | None]
"""Abre el diálogo del sistema en una carpeta. Devuelve None si se cierra sin elegir."""


class Origenes:
    """Recuerda la carpeta. La interfaz no puede pedir que se abra otra ruta."""

    def __init__(self, preguntar: PreguntarOrigen, carpeta: str = "Music") -> None:
        """`carpeta` es la de Windows, dentro de la del usuario, en la que se empieza."""
        self._preguntar = preguntar
        self._primera = Path.home() / carpeta
        self._carpeta: Path | None = None

    def elegir(self) -> Path | None:
        primera = self._primera if self._primera.is_dir() else Path.home()
        elegida = self._preguntar(self._carpeta or primera)
        if elegida is None:
            return None
        ruta = elegida.absolute()
        self._carpeta = ruta.parent
        return ruta


class CancionesElegidas:
    """La última canción elegida, que espera a que se cree el proyecto.

    La interfaz solo recibe un identificador, y vale para reintentarlo si algo falla.
    """

    def __init__(self, origenes: Origenes) -> None:
        self._origenes = origenes
        self._ultima: tuple[str, Path] | None = None

    def elegir(self) -> CancionElegida | None:
        ruta = self._origenes.elegir()
        if ruta is None:
            return None
        identificador = secrets.token_urlsafe(16)
        self._ultima = (identificador, ruta)
        return CancionElegida(id=identificador, nombre=ruta.stem, archivo=ruta.name)

    def buscar(self, identificador: str) -> Path:
        if self._ultima is None or self._ultima[0] != identificador:
            raise ErrorTubos(
                "cancion_desconocida",
                "No se sabe qué canción es.",
                "Vuelve a elegirla.",
            )
        return self._ultima[1]
