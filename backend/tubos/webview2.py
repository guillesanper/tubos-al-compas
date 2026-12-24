"""Ajuste de WebView2 que pywebview no permite cambiar con sus opciones."""

import webview

from tubos.rutas import ES_WINDOWS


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
