"""Punto de entrada: `uv run tubos`."""

import argparse
import logging
import sys

from tubos.errores import ErrorTubos


def principal() -> int:
    opciones = argparse.ArgumentParser(prog="tubos", description="Tubos al compás")
    opciones.add_argument(
        "--comprobar-arranque",
        action="store_true",
        help="abre la ventana, comprueba que la interfaz carga y la cierra",
    )
    argumentos = opciones.parse_args()
    logging.basicConfig(level=logging.WARNING)

    from tubos.aplicacion import abrir

    try:
        lista = abrir(solo_comprobar=argumentos.comprobar_arranque)
    except ErrorTubos as fallo:
        print(f"{fallo.mensaje} {fallo.solucion}", file=sys.stderr)
        return 1
    if argumentos.comprobar_arranque:
        print("Arranque correcto." if lista else "La interfaz no ha llegado a cargar.")
        return 0 if lista else 1
    return 0


if __name__ == "__main__":
    sys.exit(principal())
