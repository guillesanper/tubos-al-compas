"""Avisos cuando no hay consola ni se ha podido abrir la ventana de la aplicación."""

import sys

_ACEPTAR = 0x0
_SI_NO = 0x4
_ERROR = 0x10
_DELANTE = 0x10000
_SI = 6


def mostrar_error(texto: str, pregunta: str | None = None) -> bool:
    """Lo muestra en un cuadro de Windows y espera. Devuelve si se ha contestado que sí."""
    if sys.platform != "win32":
        return False
    import ctypes

    botones = _SI_NO if pregunta else _ACEPTAR
    completo = f"{texto}\n\n{pregunta}" if pregunta else texto
    respuesta = ctypes.windll.user32.MessageBoxW(
        None, completo, "Tubos al compás", botones | _ERROR | _DELANTE
    )
    return respuesta == _SI
