"""Servidor HTTP en 127.0.0.1, accesible solo con la clave de la sesión."""

import secrets
import socketserver
import threading
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import BinaryIO
from urllib.parse import unquote, urlsplit

from tubos.servidor.rangos import RangoImposible, interpretar_rango
from tubos.servidor.registro import RegistroArchivos

_BLOQUE = 256 * 1024
# pywebview necesita 'unsafe-eval' para comunicarse con la página. Los scripts
# solo pueden venir de este servidor.
_CSP = (
    "default-src 'self'; script-src 'self' 'unsafe-eval'; "
    "style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; "
    "media-src 'self' blob:; worker-src 'self' blob:; object-src 'none'; base-uri 'none'; "
    "frame-ancestors 'none'"
)
_MENSAJES = {
    HTTPStatus.FORBIDDEN: "Acceso denegado.",
    HTTPStatus.NOT_FOUND: "El archivo no está disponible.",
    HTTPStatus.REQUESTED_RANGE_NOT_SATISFIABLE: "El fragmento pedido no existe.",
}


class _Servidor(ThreadingHTTPServer):
    daemon_threads = True
    # En Windows, reutilizar la dirección permitiría a otro programa ocupar el puerto.
    allow_reuse_address = False

    def __init__(self, registro: RegistroArchivos, clave: str) -> None:
        self.registro = registro
        self.clave = clave
        super().__init__(("127.0.0.1", 0), _Peticion)

    def server_bind(self) -> None:
        # HTTPServer consulta aquí el nombre del equipo, lo que puede tardar segundos.
        socketserver.TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]

    def handle_error(self, request, client_address) -> None:
        """No escribe nada: la dirección de la petición contiene la clave."""


class _Peticion(BaseHTTPRequestHandler):
    server: _Servidor
    protocol_version = "HTTP/1.1"
    timeout = 60

    def version_string(self) -> str:
        return "Tubos"

    def do_GET(self) -> None:
        self._atender(con_cuerpo=True)

    def do_HEAD(self) -> None:
        self._atender(con_cuerpo=False)

    def _atender(self, con_cuerpo: bool) -> None:
        if self.headers.get_all("Host") != [f"127.0.0.1:{self.server.server_port}"]:
            return self.send_error(HTTPStatus.FORBIDDEN)
        clave, _, direccion = urlsplit(self.path).path.lstrip("/").partition("/")
        if not secrets.compare_digest(clave.encode(), self.server.clave.encode()):
            return self.send_error(HTTPStatus.FORBIDDEN)
        archivo = self.server.registro.buscar(unquote(direccion))
        if archivo is None:
            return self.send_error(HTTPStatus.NOT_FOUND)
        try:
            contenido = archivo.ruta.open("rb")
        except OSError:
            return self.send_error(HTTPStatus.NOT_FOUND)
        with contenido:
            self._entregar(contenido, archivo.tipo, con_cuerpo)

    def _entregar(self, contenido: BinaryIO, tipo: str, con_cuerpo: bool) -> None:
        tamano = contenido.seek(0, 2)
        try:
            rango = interpretar_rango(self.headers.get("Range"), tamano)
        except RangoImposible:
            return self.send_error(
                HTTPStatus.REQUESTED_RANGE_NOT_SATISFIABLE,
                cabeceras={"Content-Range": f"bytes */{tamano}"},
            )
        if rango:
            primero, ultimo = rango
            self.send_response(HTTPStatus.PARTIAL_CONTENT)
            self.send_header("Content-Range", f"bytes {primero}-{ultimo}/{tamano}")
        else:
            primero, ultimo = 0, tamano - 1
            self.send_response(HTTPStatus.OK)
        pendiente = ultimo - primero + 1
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(pendiente))
        self.send_header("Accept-Ranges", "bytes")
        self.end_headers()
        if not con_cuerpo:
            return
        contenido.seek(primero)
        try:
            while pendiente:
                bloque = contenido.read(min(_BLOQUE, pendiente))
                if not bloque:
                    # El archivo ha menguado: cerrar avisa de que la respuesta está incompleta.
                    self.close_connection = True
                    return
                self.wfile.write(bloque)
                pendiente -= len(bloque)
        except OSError:
            # Es normal: el reproductor corta la descarga al cambiar de posición.
            self.close_connection = True

    def end_headers(self) -> None:
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy", _CSP)
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        super().end_headers()

    def send_error(self, code, message=None, explain=None, cabeceras=None) -> None:
        cuerpo = _MENSAJES.get(code, "Petición no admitida.").encode()
        self.close_connection = True
        self.send_response(code)
        for nombre, valor in (cabeceras or {}).items():
            self.send_header(nombre, valor)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(cuerpo)))
        self.send_header("Connection", "close")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(cuerpo)

    def log_message(self, format, *args) -> None:
        """No registra las peticiones, porque su dirección contiene la clave."""


class ServidorLocal:
    """Ciclo de vida del servidor. Cada sesión usa un puerto y una clave nuevos."""

    def __init__(self, registro: RegistroArchivos) -> None:
        self._servidor = _Servidor(registro, secrets.token_urlsafe(32))
        self._hilo = threading.Thread(
            target=self._servidor.serve_forever,
            kwargs={"poll_interval": 0.1},
            name="servidor-local",
            daemon=True,
        )

    @property
    def puerto(self) -> int:
        return self._servidor.server_port

    def iniciar(self) -> None:
        self._hilo.start()

    def url(self, direccion: str) -> str:
        return f"http://127.0.0.1:{self.puerto}/{self._servidor.clave}/{direccion}"

    def detener(self) -> None:
        if self._hilo.is_alive():
            self._servidor.shutdown()
            self._hilo.join()
        self._servidor.server_close()
