"""Punto de entrada: `uv run tubos` o, en la versión instalada, TubosAlCompas.exe."""

import argparse
import logging
import os
import sys
import webbrowser

from tubos.avisos import mostrar_error
from tubos.errores import ErrorTubos
from tubos.rutas import NOMBRE_REGISTRO, borrar_datos, carpeta_datos

registro = logging.getLogger("tubos")
_REGISTRO_MAXIMO = 1_000_000


def _preparar_salida() -> bool:
    """Devuelve si hay consola. Sin ella, lo que se escriba en `print` se pierde.

    La versión instalada no tiene: `sys.stdout` y `sys.stderr` son None, y escribir en
    ellos, también desde una biblioteca, haría fallar la aplicación.
    """
    hay_consola = sys.stderr is not None
    for nombre in ("stdout", "stderr"):
        if getattr(sys, nombre) is None:
            setattr(sys, nombre, open(os.devnull, "w", encoding="utf-8"))  # noqa: SIM115
    return hay_consola


def _preparar_registro(hay_consola: bool) -> None:
    """Sin consola, los fallos se anotan en tubos.log, en la carpeta de datos."""
    if hay_consola:
        logging.basicConfig(level=logging.WARNING)
        return
    try:
        archivo = carpeta_datos() / NOMBRE_REGISTRO
        archivo.parent.mkdir(parents=True, exist_ok=True)
        lleno = archivo.is_file() and archivo.stat().st_size > _REGISTRO_MAXIMO
        salida = logging.FileHandler(archivo, mode="w" if lleno else "a", encoding="utf-8")
    except OSError:
        salida = logging.NullHandler()
    logging.basicConfig(
        level=logging.WARNING, format="%(asctime)s %(name)s: %(message)s", handlers=[salida]
    )


def _avisar(fallo: ErrorTubos, en_ventana: bool) -> None:
    texto = f"{fallo.mensaje}\n\n{fallo.solucion}"
    registro.error("%s", fallo)
    print(f"{fallo.mensaje} {fallo.solucion}", file=sys.stderr)
    if not en_ventana:
        return
    if fallo.codigo != "falta_webview2":
        mostrar_error(texto)
        return
    from tubos.webview2 import DESCARGA

    if mostrar_error(texto, "¿Quieres descargarlo ahora?"):
        webbrowser.open(DESCARGA)


def principal() -> int:
    hay_consola = _preparar_salida()
    opciones = argparse.ArgumentParser(prog="tubos", description="Tubos al compás")
    opciones.add_argument(
        "--comprobar-arranque",
        action="store_true",
        help="abre la ventana, comprueba que la interfaz carga y que están los programas, "
        "y la cierra",
    )
    opciones.add_argument(
        "--borrar-datos",
        action="store_true",
        help="borra los archivos temporales y el registro de fallos, sin abrir la ventana",
    )
    elegidas = opciones.parse_args()
    if elegidas.borrar_datos:
        borrar_datos()
        return 0
    solo_comprobar = elegidas.comprobar_arranque
    _preparar_registro(hay_consola)
    try:
        from tubos.aplicacion import abrir, comprobar_externos

        lista = abrir(solo_comprobar=solo_comprobar)
        if not solo_comprobar:
            return 0
        if not lista:
            raise ErrorTubos(
                "interfaz_sin_cargar",
                "La interfaz no ha llegado a cargar.",
                "Reinicia el equipo o vuelve a instalar la aplicación.",
            )
        comprobar_externos()
    except ErrorTubos as fallo:
        # Al comprobar no hay nadie que cierre el aviso: basta con el código de salida.
        _avisar(fallo, en_ventana=not hay_consola and not solo_comprobar)
        return 1
    except Exception:
        registro.exception("Fallo inesperado al arrancar")
        inesperado = ErrorTubos(
            "error_inesperado",
            "Tubos al compás no ha podido abrirse por un error inesperado.",
            "Reinicia el equipo o vuelve a instalar la aplicación. El detalle está en "
            f"{carpeta_datos() / NOMBRE_REGISTRO}"
            if not hay_consola
            else "El detalle está en el mensaje anterior.",
        )
        _avisar(inesperado, en_ventana=not hay_consola and not solo_comprobar)
        return 1
    print("Arranque correcto.")
    return 0


if __name__ == "__main__":
    sys.exit(principal())
