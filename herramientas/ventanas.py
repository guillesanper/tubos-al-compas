"""Maneja las ventanas de Windows: los diálogos para abrir y guardar, y los avisos."""

import ctypes
import sys
import time
from ctypes import wintypes

ACEPTAR, CANCELAR, SI, NO = 1, 2, 6, 7
_CERRAR = 0x0010
_ORDEN = 0x0111
_SELECCIONAR = 0x00B1
_LETRA = 0x0102
_PULSAR = 0x00F5
_LEER_TEXTO = 0x000D
_CLASE_DIALOGO = "#32770"

if sys.platform == "win32":
    _user32 = ctypes.WinDLL("user32", use_last_error=True)
    _RECORRER = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    _user32.SendMessageW.argtypes = (
        wintypes.HWND, wintypes.UINT, wintypes.WPARAM, ctypes.c_void_p
    )  # fmt: skip
    _user32.SendMessageW.restype = ctypes.c_ssize_t
    _user32.PostMessageW.argtypes = (
        wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM
    )  # fmt: skip


def _recorrer(padre: int | None) -> list[int]:
    encontradas: list[int] = []

    @_RECORRER
    def anotar(ventana, _):
        encontradas.append(ventana)
        return True

    if padre is None:
        _user32.EnumWindows(anotar, 0)
    else:
        _user32.EnumChildWindows(padre, anotar, 0)
    return encontradas


def _clase(ventana: int) -> str:
    texto = ctypes.create_unicode_buffer(256)
    _user32.GetClassNameW(ventana, texto, 256)
    return texto.value


def _texto(ventana: int) -> str:
    texto = ctypes.create_unicode_buffer(4096)
    _user32.SendMessageW(ventana, _LEER_TEXTO, 4096, texto)
    return texto.value


def _proceso(ventana: int) -> int:
    pid = wintypes.DWORD()
    _user32.GetWindowThreadProcessId(ventana, ctypes.byref(pid))
    return pid.value


def abrir_proceso(pid: int) -> int:
    """Con esto se puede saber después cómo ha terminado, aunque no sea un proceso hijo."""
    return ctypes.WinDLL("kernel32").OpenProcess(0x00100000 | 0x1000, False, pid)


def esperar_salida(proceso: int, limite: float = 30) -> int:
    """Espera a que termine y devuelve su código de salida."""
    kernel32 = ctypes.WinDLL("kernel32")
    if kernel32.WaitForSingleObject(proceso, int(limite * 1000)):
        raise TimeoutError("El proceso no termina")
    codigo = wintypes.DWORD()
    kernel32.GetExitCodeProcess(proceso, ctypes.byref(codigo))
    return codigo.value


def ventanas(pid: int) -> list[int]:
    """Las que tiene abiertas y a la vista un programa."""
    return [v for v in _recorrer(None) if _proceso(v) == pid and _user32.IsWindowVisible(v)]


def dialogos(pid: int) -> list[int]:
    return [ventana for ventana in ventanas(pid) if _clase(ventana) == _CLASE_DIALOGO]


def contenido(dialogo: int) -> list[tuple[str, str]]:
    """La clase y el texto de cada parte a la vista."""
    return [
        (_clase(hija), _texto(hija))
        for hija in _recorrer(dialogo)
        if _user32.IsWindowVisible(hija) and _texto(hija)
    ]


def aceptar(dialogo: int) -> None:
    """Pulsa «Aceptar». Los diálogos del instalador numeran sus botones a su manera."""
    for hija in _recorrer(dialogo):
        if _clase(hija) == "Button" and _texto(hija).replace("&", "") in ("Aceptar", "OK"):
            _user32.PostMessageW(hija, _PULSAR, 0, 0)


def esperar_dialogo(pid: int, limite: float = 30) -> int:
    fin = time.monotonic() + limite
    while time.monotonic() < fin:
        if encontrados := dialogos(pid):
            return encontrados[0]
        time.sleep(0.1)
    abiertas = [(_clase(v), _texto(v)) for v in ventanas(pid)]
    raise TimeoutError(f"No ha salido ningún diálogo. Ventanas abiertas: {abiertas}")


def leer_aviso(dialogo: int) -> str:
    partes = [_texto(hija) for hija in _recorrer(dialogo) if _clase(hija) == "Static"]
    return "\n".join([_texto(dialogo), *filter(None, partes)])


def responder(dialogo: int, boton: int, limite: float = 15) -> None:
    """Pulsa un botón y espera a que el diálogo se cierre."""
    if boton == ACEPTAR and not _user32.GetDlgItem(dialogo, ACEPTAR):
        boton = CANCELAR  # Si solo hay un «Aceptar», Windows le pone el número de cancelar.
    _user32.PostMessageW(dialogo, _ORDEN, boton, 0)
    fin = time.monotonic() + limite
    while _user32.IsWindow(dialogo) and _user32.IsWindowVisible(dialogo):
        if time.monotonic() > fin:
            raise TimeoutError(f"El diálogo no se cierra: {leer_aviso(dialogo)}")
        time.sleep(0.1)


def elegir_archivo(pid: int, ruta: str | None) -> None:
    """Escribe la ruta en el diálogo para abrir o guardar. Con None, lo cierra sin elegir."""
    dialogo = esperar_dialogo(pid)
    # Se rellena en varios pasos: si se escribe antes de que acabe, se pierde.
    time.sleep(1.5)
    if ruta is None:
        return responder(dialogo, CANCELAR)
    campos = [
        hija
        for hija in _recorrer(dialogo)
        if _clase(hija) == "Edit" and _user32.IsWindowVisible(hija)
    ]
    if not campos:
        raise RuntimeError("El diálogo no tiene dónde escribir el nombre.")
    # El primero es el nombre del archivo. El buscador no es un campo normal.
    # Se escribe letra a letra: al guardar, el diálogo no se entera de otra forma.
    _user32.SendMessageW(campos[0], _SELECCIONAR, 0, -1)
    for letra in ruta:
        _user32.SendMessageW(campos[0], _LETRA, ord(letra), 0)
    if (escrito := _texto(campos[0])) != ruta:
        raise RuntimeError(f"En el diálogo pone {escrito!r}")
    responder(dialogo, ACEPTAR)


def cerrar_ventana(pid: int) -> None:
    """Como al pulsar la X."""
    for ventana in ventanas(pid):
        _user32.PostMessageW(ventana, _CERRAR, 0, 0)
