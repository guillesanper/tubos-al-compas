"""Aviso al cerrar la ventana con cambios sin guardar."""

import threading
import time
from collections.abc import Callable

_ESPERA = 2.0


class Cierre:
    """Lo pregunta la interfaz, que es quien puede guardar.

    Si no responde y se insiste en cerrar, se cierra: la copia automática queda para la
    próxima vez.
    """

    def __init__(self, preguntar: Callable[[], None], cerrar: Callable[[], None]) -> None:
        self._preguntar = preguntar
        self._cerrar = cerrar
        self.sin_guardar = False
        self._permitido = False
        self._preguntado: float | None = None

    def anunciar(self, sin_guardar: bool) -> None:
        self.sin_guardar = sin_guardar
        self._preguntado = None

    def permitir(self) -> None:
        """Cierra la ventana sin preguntar más. Lo que no se ha guardado no se quiere."""
        self.sin_guardar = False
        self._permitido = True
        # Después de responder a la interfaz, que va a desaparecer.
        threading.Timer(0.1, self._cerrar).start()

    def al_cerrar(self) -> bool:
        """Lo llama la ventana. Con `False`, sigue abierta."""
        if self._permitido or not self.sin_guardar:
            return True
        ahora = time.monotonic()
        if self._preguntado is None:
            self._preguntado = ahora
            # La ventana no puede atender a la interfaz hasta que esto termine.
            threading.Thread(target=self._preguntar, daemon=True).start()
            return False
        # Un doble clic en la X no es insistir.
        return ahora - self._preguntado > _ESPERA
