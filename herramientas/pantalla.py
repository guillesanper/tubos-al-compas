"""Maneja la interfaz como un usuario, con el ratón y el teclado.

Se conecta al puerto de depuración de Chrome, Edge o WebView2. Lo usan las pruebas de la
pantalla, con el backend de verdad detrás, y la comprobación del paquete.
"""

import json
import os
import tempfile
import threading
import time
import urllib.request
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from exportacion import atender_puente, buscar_navegador
from tubos.api.puente import Puente
from tubos.audio.origenes import Origenes
from tubos.exportacion.destinos import Destinos
from tubos.proyecto import Cierre, Copias
from tubos.rutas import ES_WINDOWS, carpeta_frontend
from tubos.servidor import Medios, RegistroArchivos, ServidorLocal
from tubos.trabajos import GestorTrabajos
from tubos.trabajos.procesos import ejecutar_proceso
from websockets.sync.client import ClientConnection, connect

ESPERA = 30
_TECLAS = {
    "Tab": 9,
    "Enter": 13,
    "Escape": 27,
    " ": 32,
    "End": 35,
    "Home": 36,
    "ArrowLeft": 37,
    "ArrowUp": 38,
    "ArrowRight": 39,
    "ArrowDown": 40,
    "Delete": 46,
}
MAYUSCULAS, CONTROL = 8, 2
# En un navegador no hay pywebview: las funciones del puente se llaman por HTTP.
_PUENTE_POR_HTTP = """
window.pywebview = { api: new Proxy({}, { get: (_, metodo) =>
  // Si tuviera `then`, parecería una promesa.
  metodo === "then" ? undefined : async (...argumentos) =>
    (await fetch(`../puente/${String(metodo)}`,
      { method: "POST", body: JSON.stringify(argumentos) })).json() }) };
"""
_BUSCAR = """(texto, clase) => [...document.querySelectorAll(clase)].filter((e) => {
  const nombre = (e.getAttribute("aria-label") ?? e.closest("label")?.textContent
    ?? e.textContent).trim();
  return nombre === texto || nombre.startsWith(texto + " (");
})"""


class Pagina:
    """Una página abierta. Guarda en `errores` lo que sale en rojo en su consola."""

    def __init__(self, conexion: ClientConnection) -> None:
        self._conexion = conexion
        self._numero = 0
        self.errores: list[str] = []
        for dominio in ("Runtime", "Log", "Page"):
            self.pedir(f"{dominio}.enable")

    def pedir(self, metodo: str, **datos: Any) -> dict:
        self._numero += 1
        self._conexion.send(json.dumps({"id": self._numero, "method": metodo, "params": datos}))
        while True:
            mensaje = json.loads(self._conexion.recv(timeout=ESPERA))
            if mensaje.get("id") == self._numero:
                if "error" in mensaje:
                    raise RuntimeError(f"{metodo}: {mensaje['error']['message']}")
                return mensaje["result"]
            self._anotar(mensaje)

    def _anotar(self, mensaje: dict) -> None:
        datos = mensaje.get("params", {})
        if mensaje.get("method") == "Runtime.exceptionThrown":
            self.errores.append(json.dumps(datos["exceptionDetails"]))
        elif mensaje.get("method") == "Runtime.consoleAPICalled" and datos["type"] == "error":
            self.errores.append(json.dumps(datos["args"]))
        elif mensaje.get("method") == "Log.entryAdded" and datos["entry"]["level"] == "error":
            self.errores.append(f"{datos['entry']['text']} {datos['entry'].get('url', '')}")

    def evaluar(self, codigo: str) -> Any:
        """El valor de una expresión de JavaScript. Si es una promesa, espera."""
        salida = self.pedir(
            "Runtime.evaluate", expression=codigo, awaitPromise=True, returnByValue=True
        )
        if "exceptionDetails" in salida:
            raise RuntimeError(json.dumps(salida["exceptionDetails"]))
        return salida["result"].get("value")

    def esperar(self, codigo: str, limite: float = ESPERA) -> Any:
        """Espera a que la expresión deje de ser falsa y la devuelve."""
        fin = time.monotonic() + limite
        while not (valor := self.evaluar(codigo)):
            if time.monotonic() > fin:
                raise TimeoutError(f"No se cumple {codigo}. La página dice:\n{self.texto()}")
            time.sleep(0.02)
        return valor

    def texto(self) -> str:
        return self.evaluar("document.body?.innerText ?? ''")

    def esperar_texto(self, texto: str, limite: float = ESPERA) -> None:
        self.esperar(f"document.body?.innerText.includes({json.dumps(texto)})", limite)

    def _elemento(self, nombre: str, clase: str) -> str:
        return f"({_BUSCAR})({json.dumps(nombre)}, {json.dumps(clase)})[0]"

    def esta(self, nombre: str, clase: str = "button, input") -> bool:
        """Si hay un control con ese nombre y se puede usar."""
        return self.evaluar(f"{self._elemento(nombre, clase)}?.disabled === false")

    def pulsar(self, nombre: str, veces: int = 1, dentro: str = "") -> None:
        """Pulsa con el ratón un botón o una opción, cuando se pueda usar.

        Con `dentro`, solo busca en esa parte de la página.
        """
        elemento = self._elemento(nombre, f"{dentro} button, {dentro} input")
        self.esperar(f"{elemento}?.disabled === false")
        x, y = self.evaluar(
            f"(() => {{ const e = {elemento}; e.scrollIntoView({{ block: 'center' }});"
            "const r = e.getBoundingClientRect();"
            "return [r.x + r.width / 2, r.y + r.height / 2] })()"
        )
        raton = {"x": x, "y": y, "button": "left"}
        for vez in range(1, veces + 1):
            self.pedir("Input.dispatchMouseEvent", type="mousePressed", clickCount=vez, **raton)
            self.pedir("Input.dispatchMouseEvent", type="mouseReleased", clickCount=vez, **raton)

    def teclear(
        self, tecla: str, veces: int = 1, con: int = 0, durante: float | None = None
    ) -> None:
        """`con` es MAYUSCULAS o CONTROL si se mantienen pulsadas.

        `durante` son los segundos que se mantiene apretada.
        """
        codigo = "Space" if tecla == " " else f"Key{tecla.upper()}"
        datos = {"key": tecla, "code": tecla if len(tecla) > 1 else codigo, "modifiers": con}
        datos["windowsVirtualKeyCode"] = _TECLAS.get(tecla) or ord(tecla.upper())
        texto = {"Enter": "\r", " ": " "}.get(tecla)
        for _ in range(veces):
            self.pedir(
                "Input.dispatchKeyEvent",
                type="keyDown" if texto else "rawKeyDown",
                **datos,
                **({"text": texto} if texto else {}),
            )
            if durante:
                time.sleep(durante)
            self.pedir("Input.dispatchKeyEvent", type="keyUp", **datos)

    def escribir(self, nombre: str, texto: str) -> None:
        """Cambia lo que pone en un campo y pulsa Intro."""
        self.pulsar(nombre)
        self.evaluar("document.activeElement.select()")
        self.pedir("Input.insertText", text=texto)
        self.teclear("Enter")

    def enfocar(self, nombre: str, limite: int = 60) -> None:
        """Llega con el tabulador hasta un control, como quien no usa el ratón."""
        elemento = self._elemento(nombre, "button, input")
        for _ in range(limite):
            if self.evaluar(f"document.activeElement === {elemento}"):
                return
            self.teclear("Tab")
        raise AssertionError(f"No se llega con el tabulador a «{nombre}»")

    def fijar_tono(self, semitonos: int) -> None:
        """Mueve la barra del tono con las flechas."""
        self.esperar(f"{self._elemento('Tono', 'input')}?.disabled === false")
        self.evaluar(f"{self._elemento('Tono', 'input')}.focus()")
        actual = self.evaluar(f"{self._elemento('Tono', 'input')}.valueAsNumber")
        pasos = semitonos - int(actual)
        self.teclear("ArrowRight" if pasos > 0 else "ArrowLeft", abs(pasos))


@contextmanager
def conectar(puerto: int, limite: float = ESPERA) -> Iterator[Pagina]:
    """Se conecta a la primera página abierta en ese puerto de depuración."""
    fin = time.monotonic() + limite
    while True:
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{puerto}/json", timeout=5) as lista:
                paginas = [p for p in json.load(lista) if p["type"] == "page"]
            if paginas:
                break
        except OSError:
            pass
        if time.monotonic() > fin:
            raise TimeoutError(f"No hay ninguna página en el puerto {puerto}")
        time.sleep(0.1)
    direccion = paginas[0]["webSocketDebuggerUrl"]
    with connect(direccion, max_size=None, proxy=None) as conexion:
        yield Pagina(conexion)


@contextmanager
def abrir_navegador() -> Iterator[int]:
    """Abre un navegador sin ventana y da su puerto de depuración."""
    cerrar = threading.Event()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as perfil:
        orden = [buscar_navegador(), "--headless", "--no-first-run", f"--user-data-dir={perfil}"]
        orden += ["--remote-debugging-port=0", "--window-size=1280,800"]
        # Chromium se niega a usar su aislamiento con el usuario root.
        if not ES_WINDOWS and os.geteuid() == 0:
            orden.append("--no-sandbox")
        hilo = threading.Thread(target=ejecutar_proceso, args=([*orden, "about:blank"], cerrar))
        hilo.start()
        try:
            anotado = Path(perfil) / "DevToolsActivePort"
            fin = time.monotonic() + ESPERA
            while not (anotado.is_file() and "\n" in anotado.read_text()):
                if time.monotonic() > fin or not hilo.is_alive():
                    raise TimeoutError("El navegador no se ha abierto.")
                time.sleep(0.05)
            yield int(anotado.read_text().split()[0])
        finally:
            cerrar.set()
            hilo.join()


@contextmanager
def servir_aplicacion(
    temporales: Path,
    preguntar_cancion: Callable[[Path], Path | None],
    preguntar_destino: Callable[[Path, str], Path | None],
    preguntar_proyecto: Callable[[Path], Path | None] = lambda _: None,
    copias: Path | None = None,
    preguntar_midi: Callable[[Path], Path | None] = lambda _: None,
    preguntar_imagen: Callable[[Path], Path | None] = lambda _: None,
) -> Iterator[tuple[str, Puente]]:
    """El backend y la interfaz compilada, sin ventana. Da su dirección y el puente."""
    archivos = RegistroArchivos()
    archivos.registrar_carpeta("app", carpeta_frontend())
    servidor = ServidorLocal(archivos)
    trabajos = GestorTrabajos(temporales)
    medios = Medios(temporales / "medios", archivos, servidor)
    puente = Puente(
        trabajos,
        medios,
        Destinos(preguntar_destino),
        Origenes(preguntar_cancion),
        Origenes(preguntar_proyecto),
        Origenes(preguntar_midi),
        Origenes(preguntar_imagen),
        Copias(copias or temporales / "copias"),
        Cierre(lambda: None, lambda: None),
    )
    atender_puente(servidor, puente)
    servidor.iniciar()
    try:
        yield servidor.url("app/index.html"), puente
    finally:
        medios.descartar_recepciones()
        trabajos.cerrar()
        puente._cerrar()
        servidor.detener()


def cargar(pagina: Pagina, direccion: str, antes: str = "") -> None:
    """Abre la aplicación en la página. `antes` se ejecuta antes que ella."""
    pagina.pedir("Page.addScriptToEvaluateOnNewDocument", source=_PUENTE_POR_HTTP + antes)
    pagina.pedir("Page.navigate", url=direccion)
    pagina.esperar_texto("Versión")
