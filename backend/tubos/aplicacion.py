"""Ventana de la aplicación."""

import threading
from pathlib import Path

import webview

from tubos.api.puente import Puente
from tubos.audio.origenes import (
    FILTRO,
    FILTRO_IMAGEN,
    FILTRO_MIDI,
    FILTRO_PROYECTO,
    Origenes,
)
from tubos.errores import ErrorTubos
from tubos.exportacion.destinos import Destinos
from tubos.proyecto import Cierre, Copias
from tubos.rutas import (
    ES_WINDOWS,
    carpeta_copias,
    carpeta_frontend,
    crear_temporales_de_sesion,
    empaquetada,
    llevar_lo_temporal_a,
)
from tubos.servidor import Medios, RegistroArchivos, ServidorLocal
from tubos.trabajos import GestorTrabajos
from tubos.trabajos.comprobacion import comprobar_programas
from tubos.trabajos.contexto import ContextoTrabajo
from tubos.webview2 import evitar_copia_de_peticiones, exigir_webview2

_ESPERA_DE_ARRANQUE = 30
_FILTROS = {
    ".mp4": "Vídeo MP4 (*.mp4)",
    ".wav": "Audio WAV (*.wav)",
    ".tubos": FILTRO_PROYECTO,
    ".mid": "Archivo MIDI (*.mid)",
}


def abrir(solo_comprobar: bool = False) -> bool:
    """Abre la ventana y espera a que se cierre.

    Con `solo_comprobar`, la cierra en cuanto la interfaz ha cargado y ha
    hablado con el backend. Devuelve si eso ha llegado a ocurrir.
    """
    exigir_webview2()
    frontend = carpeta_frontend()
    if not (frontend / "index.html").is_file():
        raise ErrorTubos(
            "interfaz_sin_compilar",
            "Falta la interfaz compilada.",
            "Vuelve a instalar la aplicación."
            if empaquetada()
            else "Ejecuta: npm --prefix frontend run build",
        )
    archivos = RegistroArchivos()
    archivos.registrar_carpeta("app", frontend)
    servidor = ServidorLocal(archivos)
    temporales = crear_temporales_de_sesion()
    llevar_lo_temporal_a(temporales / "navegador")
    trabajos = GestorTrabajos(temporales)
    medios = Medios(temporales / "medios", archivos, servidor)

    def preguntar_destino(carpeta: Path, nombre: str) -> Path | None:
        elegidas = ventana.create_file_dialog(
            webview.FileDialog.SAVE,
            directory=str(carpeta),
            save_filename=nombre,
            file_types=(_FILTROS[Path(nombre).suffix],),
        )
        return Path(elegidas[0]) if elegidas else None

    def preguntar_origen(carpeta: Path, filtro: str) -> Path | None:
        elegidas = ventana.create_file_dialog(
            webview.FileDialog.OPEN, directory=str(carpeta), file_types=(filtro,)
        )
        return Path(elegidas[0]) if elegidas else None

    cierre = Cierre(
        # La interfaz lo escucha en `estado/archivo.ts`.
        preguntar=lambda: ventana.run_js("window.dispatchEvent(new Event('cerrar'))"),
        cerrar=lambda: ventana.destroy(),
    )
    puente = Puente(
        trabajos,
        medios,
        Destinos(preguntar_destino),
        Origenes(lambda carpeta: preguntar_origen(carpeta, FILTRO)),
        Origenes(lambda carpeta: preguntar_origen(carpeta, FILTRO_PROYECTO), "Documents"),
        Origenes(lambda carpeta: preguntar_origen(carpeta, FILTRO_MIDI), "Documents"),
        Origenes(lambda carpeta: preguntar_origen(carpeta, FILTRO_IMAGEN), "Pictures"),
        Copias(carpeta_copias()),
        cierre,
    )
    servidor.iniciar()
    try:
        ventana = webview.create_window(
            "Tubos al compás",
            servidor.url("app/index.html"),
            js_api=puente,
            width=1280,
            height=800,
            min_size=(960, 640),
        )
        ventana.events.closing += cierre.al_cerrar
        evitar_copia_de_peticiones(ventana)

        def cerrar_al_cargar() -> None:
            puente._interfaz_lista.wait(_ESPERA_DE_ARRANQUE)
            ventana.destroy()

        # En Windows se exige WebView2: el motor antiguo no puede con la interfaz.
        webview.start(
            cerrar_al_cargar if solo_comprobar else None,
            gui="edgechromium" if ES_WINDOWS else None,
        )
    finally:
        medios.descartar_recepciones()
        trabajos.cerrar()
        puente._cerrar()
        servidor.detener()
    return puente._interfaz_lista.is_set()


def comprobar_externos() -> None:
    """Ejecuta los programas externos. Da un error si falta alguno o no arranca."""
    comprobar_programas(ContextoTrabajo(Path(), threading.Event(), lambda *_: None))
