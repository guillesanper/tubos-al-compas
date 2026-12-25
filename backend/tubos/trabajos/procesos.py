"""Ejecución de programas externos que se pueden cancelar."""

import contextlib
import os
import signal
import subprocess
import threading
from collections import deque
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import BinaryIO

from tubos.rutas import ES_WINDOWS

_LINEAS_GUARDADAS = 200


def _terminar_arbol(proceso: subprocess.Popen) -> None:
    """Termina el proceso y todos los que haya creado."""
    if ES_WINDOWS:
        subprocess.run(
            ["taskkill", "/T", "/F", "/PID", str(proceso.pid)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=subprocess.CREATE_NO_WINDOW,
            check=False,
        )
        if proceso.poll() is None:
            proceso.kill()
    else:
        with contextlib.suppress(ProcessLookupError):
            os.killpg(proceso.pid, signal.SIGKILL)
    proceso.wait()


def ejecutar_proceso(
    orden: Sequence[str | Path],
    cancelado: threading.Event,
    al_leer_linea: Callable[[str], None] | None = None,
    al_abrir_entrada: Callable[[BinaryIO], None] | None = None,
    carpeta: Path | None = None,
) -> tuple[int, str]:
    """Ejecuta un programa y devuelve su código de salida y sus últimas líneas.

    Si se activa `cancelado`, o falla `al_leer_linea`, termina el programa y
    sus procesos hijos antes de volver.

    `al_abrir_entrada` recibe la entrada del programa y vuelve enseguida: quien escriba
    en ella lo hace desde otro hilo y la cierra al acabar. Si el programa termina antes,
    escribir falla con `OSError` o `ValueError`. Sin esta función, la entrada está vacía.

    `carpeta` es desde la que trabaja el programa. Con ella se le pueden dar rutas relativas.
    """
    opciones = (
        {"creationflags": subprocess.CREATE_NO_WINDOW}
        if ES_WINDOWS
        else {"start_new_session": True}
    )
    proceso = subprocess.Popen(
        [str(parte) for parte in orden],
        stdin=subprocess.PIPE if al_abrir_entrada else subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        cwd=carpeta,
        **opciones,
    )
    lineas: deque[str] = deque(maxlen=_LINEAS_GUARDADAS)
    fallos: list[Exception] = []

    def leer() -> None:
        # Hay que leer siempre la salida: si se llena, el programa se bloquea.
        for linea in proceso.stdout:
            lineas.append(linea.rstrip("\n"))
            if al_leer_linea and not fallos:
                try:
                    al_leer_linea(lineas[-1])
                except Exception as fallo:
                    fallos.append(fallo)

    lector = threading.Thread(target=leer, name="salida-de-proceso", daemon=True)
    lector.start()
    try:
        if al_abrir_entrada:
            al_abrir_entrada(proceso.stdin.buffer)
        while proceso.poll() is None and not cancelado.is_set() and not fallos:
            try:
                proceso.wait(timeout=0.05)
            except subprocess.TimeoutExpired:
                continue
    finally:
        if proceso.poll() is None:
            _terminar_arbol(proceso)
        if proceso.stdin:
            # Ya no la lee nadie: puede fallar al vaciar lo que quedara por escribir.
            with contextlib.suppress(OSError, ValueError):
                proceso.stdin.close()
        lector.join(timeout=5)
        if not lector.is_alive():
            proceso.stdout.close()
    if fallos:
        raise fallos[0]
    return proceso.returncode, "\n".join(lineas)
