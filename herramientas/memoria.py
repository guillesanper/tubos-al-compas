"""Pico de memoria de este programa y de todos los que abre."""

import threading
from collections import Counter

import psutil

_SEGUNDOS_ENTRE_LECTURAS = 0.5


def _ocupada(proceso: psutil.Process) -> int:
    """Bytes de un proceso, sin contar varias veces lo que comparte con otros.

    En Linux, lo compartido se reparte entre quienes lo usan (PSS). En Windows no existe esa
    medida y solo se cuenta lo que es suyo (USS).
    """
    memoria = proceso.memory_full_info()
    return getattr(memoria, "pss", memoria.uss)


class MedidorMemoria:
    """Suma, en cada lectura, la memoria de este proceso y de sus descendientes."""

    def __init__(self) -> None:
        self.pico = 0
        self.reparto: Counter[str] = Counter()
        """Bytes de cada programa en el momento del pico."""
        self._parar = threading.Event()
        self._hilo = threading.Thread(target=self._vigilar, daemon=True)

    def __enter__(self) -> "MedidorMemoria":
        self._hilo.start()
        return self

    def __exit__(self, *_) -> None:
        self._parar.set()
        self._hilo.join()

    def _vigilar(self) -> None:
        propio = psutil.Process()
        while True:
            reparto: Counter[str] = Counter()
            for proceso in [propio, *propio.children(recursive=True)]:
                try:
                    reparto[proceso.name()] += _ocupada(proceso)
                except psutil.Error:
                    # Ha terminado entre una llamada y la siguiente.
                    continue
            if reparto.total() > self.pico:
                self.pico, self.reparto = reparto.total(), reparto
            if self._parar.wait(_SEGUNDOS_ENTRE_LECTURAS):
                return

    def __str__(self) -> str:
        partes = [f"{nombre} {valor / 1e6:.0f}" for nombre, valor in self.reparto.most_common()]
        return f"{self.pico / 1e6:.0f} MB ({', '.join(partes)})"
