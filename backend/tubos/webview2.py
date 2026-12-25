"""Lo que pywebview no hace con WebView2: comprobar que está y evitar que copie las peticiones."""

import sys

import webview

from tubos.errores import ErrorTubos
from tubos.rutas import ES_WINDOWS

DESCARGA = "https://go.microsoft.com/fwlink/p/?LinkId=2124703"
"""Instalador de WebView2, de Microsoft."""
_CLIENTE = r"Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"


def hay_webview2() -> bool:
    """Lo mira donde dice Microsoft: puede estar para todo el equipo o solo para el usuario."""
    if sys.platform != "win32":
        return True
    import winreg

    for raiz, clave in (
        (winreg.HKEY_LOCAL_MACHINE, rf"SOFTWARE\WOW6432Node\{_CLIENTE}"),
        (winreg.HKEY_CURRENT_USER, rf"Software\{_CLIENTE}"),
    ):
        try:
            with winreg.OpenKey(raiz, clave) as abierta:
                version, _ = winreg.QueryValueEx(abierta, "pv")
        except OSError:
            continue
        if version not in ("", "0.0.0.0"):
            return True
    return False


def exigir_webview2() -> None:
    """Sin él, pywebview usaría el motor de Internet Explorer y la ventana saldría en blanco."""
    if not hay_webview2():
        raise ErrorTubos(
            "falta_webview2",
            "Falta WebView2, el componente de Windows con el que se muestra la aplicación.",
            f"Descárgalo de {DESCARGA}, instálalo y vuelve a abrir Tubos al compás.",
        )


def evitar_copia_de_peticiones(ventana: webview.Window) -> None:
    """Impide que WebView2 copie a este proceso el cuerpo de cada petición de la página.

    pywebview pide que se le avise de todas, para sus eventos `request_sent` y
    `response_received`, que aquí no se usan. Con cada aviso, WebView2 copia lo que se envía, y
    esa memoria no se libera a tiempo: con el plan B se acumulaban todos los fotogramas,
    3 MB cada uno, y cada envío tardaba 40 ms más.

    Hay que llamarla antes de `webview.start`. Fuera de Windows no hace nada.
    """
    if ES_WINDOWS:
        ventana.events.initialized += _cambiar_arranque


def _cambiar_arranque() -> None:
    # Solo se puede importar cuando pywebview ya ha cargado .NET.
    from webview.platforms.edgechromium import CoreWebView2WebResourceContext, EdgeChrome

    original = EdgeChrome.on_webview_ready
    if original.__module__ == __name__:
        return

    def on_webview_ready(self, sender, args) -> None:
        original(self, sender, args)
        if args.IsSuccess:
            nucleo = sender.CoreWebView2
            nucleo.RemoveWebResourceRequestedFilter("*", CoreWebView2WebResourceContext.All)
            nucleo.WebResourceResponseReceived -= self.on_web_resource_response

    EdgeChrome.on_webview_ready = on_webview_ready
