"""Qué canción elige el usuario."""

from collections.abc import Callable
from pathlib import Path

FILTRO = "Canciones (*.mp3;*.wav;*.flac;*.ogg)"

PreguntarCancion = Callable[[Path], Path | None]
"""Abre el diálogo del sistema en una carpeta. Devuelve None si se cierra sin elegir."""


def _carpeta_de_musica() -> Path:
    musica = Path.home() / "Music"
    return musica if musica.is_dir() else Path.home()


class Origenes:
    """Recuerda la carpeta. La interfaz no puede pedir que se abra otra ruta."""

    def __init__(self, preguntar: PreguntarCancion) -> None:
        self._preguntar = preguntar
        self._carpeta: Path | None = None

    def elegir(self) -> Path | None:
        elegida = self._preguntar(self._carpeta or _carpeta_de_musica())
        if elegida is None:
            return None
        ruta = elegida.absolute()
        self._carpeta = ruta.parent
        return ruta
