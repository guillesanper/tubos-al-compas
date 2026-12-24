"""Fotogramas que la interfaz envía al servidor y pasan directamente a un programa."""

import contextlib
import threading
from typing import BinaryIO

from tubos.servidor.recepciones import RecepcionCerrada, TrozoMalSituado


class EntradaFotogramas:
    """Pasa cada fotograma a la entrada de un programa, sin guardarlo.

    `escribir` no vuelve hasta que el programa ha leído el fotograma. Como la
    interfaz espera la respuesta para enviar el siguiente, el programa marca el ritmo.
    """

    def __init__(self, tamano_fotograma: int, total: int) -> None:
        if tamano_fotograma <= 0 or total <= 0:
            raise ValueError(f"Entrada imposible: {total} fotogramas de {tamano_fotograma} bytes")
        self.total = total
        self._tamano_fotograma = tamano_fotograma
        self._recibidos = 0
        self._tuberia: BinaryIO | None = None
        self._preparada = threading.Event()
        self._cerrada = threading.Event()
        self._cerrojo = threading.Lock()

    def conectar(self, tuberia: BinaryIO) -> None:
        """Empieza a pasar fotogramas a `tuberia`. Los que ya han llegado están esperando."""
        self._tuberia = tuberia
        self._preparada.set()

    def cerrar(self) -> None:
        """No admite más fotogramas. Se llama cuando el programa ya ha terminado."""
        self._cerrada.set()
        self._preparada.set()

    def escribir(self, posicion: int, datos: bytes) -> None:
        """Pasa un fotograma entero. `posicion` cuenta los bytes desde el primero."""
        with self._cerrojo:
            self._preparada.wait()
            if self._cerrada.is_set():
                raise RecepcionCerrada
            esperada = self._recibidos * self._tamano_fotograma
            sobra = self._recibidos == self.total
            if sobra or posicion != esperada or len(datos) != self._tamano_fotograma:
                raise TrozoMalSituado
            try:
                self._tuberia.write(datos)
                self._tuberia.flush()
            except (OSError, ValueError):
                # El programa ha terminado antes de tiempo. Se espera a que el trabajo sepa
                # por qué: si se respondiera ya, la interfaz lo cancelaría y se perdería.
                self._cerrada.wait()
                raise RecepcionCerrada from None
            self._recibidos += 1
            if self._recibidos == self.total:
                # Es la señal de que no hay más. Si falla, el programa dirá el motivo.
                with contextlib.suppress(OSError):
                    self._tuberia.close()
