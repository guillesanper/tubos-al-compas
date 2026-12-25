"""Qué canción, qué proyecto, qué archivo MIDI o qué imagen elige el usuario."""

from collections.abc import Callable
from pathlib import Path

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
