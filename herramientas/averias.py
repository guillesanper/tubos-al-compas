"""Estropea el arranque de la aplicación empaquetada y lee el aviso que sale. Solo en Windows.

    uv run python herramientas/averias.py build\\paquete\\TubosAlCompas\\TubosAlCompas.exe

Hace falta ser administrador: para que falte WebView2, cambia un momento su versión en el
registro de Windows. Al terminar deja todo como estaba.
"""

import argparse
import sys
import tempfile
import winreg
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import ventanas
from recorrido import bien, lanzar
from tubos.webview2 import _CLIENTE

_CLAVES = (
    (winreg.HKEY_LOCAL_MACHINE, rf"SOFTWARE\WOW6432Node\{_CLIENTE}"),
    (winreg.HKEY_CURRENT_USER, rf"Software\{_CLIENTE}"),
)


@contextmanager
def sin_webview2() -> Iterator[None]:
    anteriores = []
    try:
        for raiz, clave in _CLAVES:
            try:
                abierta = winreg.OpenKey(raiz, clave, 0, winreg.KEY_READ | winreg.KEY_WRITE)
            except FileNotFoundError:
                continue
            anteriores.append((abierta, winreg.QueryValueEx(abierta, "pv")[0]))
            winreg.SetValueEx(abierta, "pv", 0, winreg.REG_SZ, "0.0.0.0")
        yield
    finally:
        for abierta, version in anteriores:
            winreg.SetValueEx(abierta, "pv", 0, winreg.REG_SZ, version)
            abierta.Close()


@contextmanager
def sin_carpeta(carpeta: Path) -> Iterator[None]:
    apartada = carpeta.with_name(carpeta.name + "-apartada")
    carpeta.rename(apartada)
    try:
        yield
    finally:
        apartada.rename(carpeta)


def comprobar(ruta: Path, esperado: list[str], boton: int, **entorno: str) -> None:
    proceso = lanzar(ruta, **entorno)
    try:
        dialogo = ventanas.esperar_dialogo(proceso.pid, 60)
        aviso = ventanas.leer_aviso(dialogo)
        print(f"--- Aviso:\n{aviso}\n---")
        for parte in esperado:
            bien(parte in aviso, f"El aviso dice «{parte}»")
        abierto = ventanas.abrir_proceso(proceso.pid)
        ventanas.responder(dialogo, boton)
        codigo = ventanas.esperar_salida(abierto)
        bien(codigo == 1, f"Al cerrarlo, la aplicación termina con el código {codigo}")
    finally:
        if proceso.is_running():
            proceso.kill()


def principal() -> int:
    opciones = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    opciones.add_argument("ejecutable", type=Path)
    ruta = opciones.parse_args().ejecutable.resolve()
    with sin_webview2():
        comprobar(ruta, ["Falta WebView2", "¿Quieres descargarlo ahora?"], ventanas.NO)
    with sin_carpeta(ruta.parent / "_internal" / "frontend"):
        comprobar(ruta, ["Falta la interfaz", "Vuelve a instalar"], ventanas.ACEPTAR)
    with tempfile.TemporaryDirectory() as nombre:
        # Un archivo donde deberían ir los datos: no se puede escribir en esa carpeta.
        ocupada = Path(nombre) / "ocupada"
        ocupada.write_text("")
        comprobar(
            ruta,
            ["No se puede escribir en la carpeta", str(ocupada)],
            ventanas.ACEPTAR,
            LOCALAPPDATA=str(ocupada),
        )
    return 0


if __name__ == "__main__":
    sys.exit(principal())
