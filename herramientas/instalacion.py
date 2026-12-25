"""Instala, actualiza y desinstala la aplicación, y busca lo que haya dejado. Solo en Windows.

    uv run python herramientas/instalacion.py anterior.msi nueva.msi

Necesita dos MSI de versiones distintas. Es para Actions: si la aplicación estuviera instalada
en el equipo, la quitaría.
"""

import argparse
import contextlib
import os
import subprocess
import sys
import tempfile
import time
import winreg
from collections.abc import Callable, Iterator
from pathlib import Path

import psutil
import ventanas
from recorrido import NOMBRE, abiertas, aplicacion, bien, cerrar, recorrer

NOMBRE_VISIBLE = "Tubos al compás"
LOCAL = Path(os.environ["LOCALAPPDATA"])
PROGRAMA = LOCAL / "Programs" / "TubosAlCompas"
DATOS = LOCAL / "TubosAlCompas"
ACCESO = (
    Path(os.environ["APPDATA"]) / r"Microsoft\Windows\Start Menu\Programs" / f"{NOMBRE_VISIBLE}.lnk"
)
_DESINSTALAR = r"Software\Microsoft\Windows\CurrentVersion\Uninstall"
_REINICIAR = 3010


def msi(opcion: str, archivo: Path, *, ventana: bool = False, limite: float = 180) -> int:
    """Ejecuta msiexec. Con `ventana` se ve como con un doble clic, y se acepta lo que pregunte."""
    registro = Path(tempfile.gettempdir()) / "instalacion.log"
    orden = f'msiexec {opcion} "{archivo}" {"/qb" if ventana else "/qn"} /norestart'
    proceso = subprocess.Popen(f'{orden} /l*v "{registro}"')
    fin = time.monotonic() + limite
    vistos = set()
    while proceso.poll() is None:
        if time.monotonic() > fin:
            proceso.kill()
            raise TimeoutError(f"msiexec {opcion} no termina")
        if ventana:
            for dialogo in ventanas.dialogos(proceso.pid):
                partes = ventanas.contenido(dialogo)
                botones = [texto for clase, texto in partes if clase == "Button"]
                if botones in (["Cancel"], ["Cancelar"]):
                    continue  # La barra de progreso.
                if dialogo not in vistos:
                    vistos.add(dialogo)
                    print(f"  Windows pregunta: {partes}")
                    if botones:
                        ventanas.aceptar(dialogo)
        time.sleep(1)
    print(f"  msiexec {opcion} {archivo.name}: código {proceso.returncode}", flush=True)
    if proceso.returncode not in (0, _REINICIAR):
        lineas = registro.read_text("utf-16", "replace").splitlines()
        interesan = (
            "Error",
            "error",
            "RESTART MANAGER",
            "Restart Manager",
            "in use",
            "Return value 3",
        )
        print("\n".join([x for x in lineas if any(p in x for p in interesan)][-40:]))
    return proceso.returncode


def _subclaves(raiz: int, clave: str) -> Iterator[str]:
    with contextlib.suppress(OSError), winreg.OpenKey(raiz, clave) as abierta:
        for i in range(winreg.QueryInfoKey(abierta)[0]):
            yield f"{clave}\\{winreg.EnumKey(abierta, i)}"


def instaladas() -> list[str]:
    """Las versiones que salen en «Aplicaciones instaladas»."""
    versiones = []
    for raiz in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        for clave in _subclaves(raiz, _DESINSTALAR):
            with contextlib.suppress(OSError), winreg.OpenKey(raiz, clave) as abierta:
                if winreg.QueryValueEx(abierta, "DisplayName")[0] == NOMBRE_VISIBLE:
                    versiones.append(winreg.QueryValueEx(abierta, "DisplayVersion")[0])
    return versiones


def _en_el_registro() -> set[str]:
    """Claves y valores del usuario en los que aparece la aplicación."""
    encontradas = set()
    for texto in ("TubosAlCompas", NOMBRE_VISIBLE):
        orden = ["reg", "query", r"HKCU\Software", "/s", "/f", texto]
        salida = subprocess.run(orden, capture_output=True, timeout=120).stdout.decode("oem")
        clave = ""
        for linea in salida.splitlines():
            if linea.startswith("HKEY"):
                clave = linea
                if "tubos" in linea.lower():
                    encontradas.add(linea)
            elif linea.startswith("    "):
                encontradas.add(f"{clave} > {linea.strip()}")
    return encontradas


def huellas() -> set[str]:
    """Todo lo que hay en el equipo que tenga que ver con la aplicación."""
    encontradas = _en_el_registro()
    for base in (LOCAL, Path(os.environ["APPDATA"]), Path.home() / "Desktop"):
        for carpeta, carpetas, archivos in os.walk(base):
            for nombre in [*carpetas, *archivos]:
                if "tubos" in nombre.lower():
                    encontradas.add(str(Path(carpeta) / nombre))
    encontradas |= {str(ruta) for ruta in Path(tempfile.gettempdir()).iterdir()}
    return encontradas


def _paso(titulo: str) -> None:
    print(f"\n== {titulo}", flush=True)


def _instalada_y_funciona(version: str, desde: Path = ACCESO) -> None:
    bien(instaladas() == [version], f"Solo está instalada la {version}: {instaladas()}")
    with aplicacion(desde) as (proceso, pagina):
        bien(Path(proceso.exe()) == PROGRAMA / NOMBRE, "Se abre la aplicación instalada")
        bien(f"Versión {version}" in pagina.texto(), f"Dice que es la versión {version}")
        cerrar(proceso)


def _nada(antes: set[str]) -> None:
    # msiexec y WebView2 pueden tardar un poco en soltar lo suyo.
    fin = time.monotonic() + 15
    while (quedan := huellas() - antes) and time.monotonic() < fin:
        time.sleep(1)
    quedan = {x for x in quedan if not x.endswith("instalacion.log")}
    for resto in sorted(quedan)[:40]:
        print(f"  Queda: {resto}")
    bien(not PROGRAMA.exists(), "No queda la carpeta del programa")
    bien(not ACCESO.exists(), "No queda el acceso directo")
    bien(not DATOS.exists(), "No quedan datos")
    bien(instaladas() == [], "No sale en las aplicaciones instaladas")
    bien(not quedan, f"No queda ningún rastro ({len(quedan)})")


def _con_ella_abierta(hacer: Callable[[], None]) -> None:
    """Hace algo con la aplicación abierta y transportando una canción."""
    with aplicacion(ACCESO) as (proceso, _):
        hacer()
        with contextlib.suppress(psutil.TimeoutExpired):
            proceso.wait(timeout=10)
        print(f"  La aplicación {'sigue abierta' if proceso.is_running() else 'se ha cerrado'}")


def probar(anterior: Path, nueva: Path) -> None:
    versiones = [ruta.stem.split("-")[-1] for ruta in (anterior, nueva)]
    if abiertas() or instaladas():
        raise SystemExit("La aplicación ya está instalada o abierta en este equipo.")
    es_admin = subprocess.run(["net", "session"], capture_output=True).returncode == 0
    print(
        f"Usuario {os.environ['USERNAME']}, {'' if es_admin else 'sin '}permisos de administrador"
    )
    print(f"Sus datos van en {LOCAL}")
    antes = huellas()
    fallos = []

    def prueba(titulo: str, *pasos: Callable[[], object]) -> None:
        _paso(titulo)
        try:
            for paso in pasos:
                paso()
        except Exception as fallo:
            print(f"FALLA: {type(fallo).__name__}: {fallo}", flush=True)
            fallos.append(titulo)

    def ejecutar(opcion: str, archivo: Path, **opciones) -> Callable[[], None]:
        def hacerlo() -> None:
            codigo = msi(opcion, archivo, **opciones)
            bien(codigo == 0, f"msiexec termina bien, con el código {codigo}")

        return hacerlo

    prueba(
        "Instalar",
        ejecutar("/i", anterior),
        lambda: bien(ACCESO.is_file(), "Está el acceso directo en el menú Inicio"),
        lambda: _instalada_y_funciona(versiones[0]),
    )

    def usar() -> None:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as nombre:
            recorrer(ACCESO, Path(nombre))

    prueba("Usar la aplicación instalada", usar)

    def preparar_datos() -> None:
        DATOS.mkdir(exist_ok=True)
        (DATOS / "tubos.log").write_text("un fallo anterior\n", encoding="utf-8")
        (PROGRAMA / "de otra version.txt").unlink(missing_ok=True)

    def conserva() -> None:
        bien("anterior" in (DATOS / "tubos.log").read_text("utf-8"), "Conserva el registro")

    prueba(
        "Actualizar",
        preparar_datos,
        lambda: bien(
            (PROGRAMA / "solo en la anterior.txt").is_file(),
            "La anterior tiene un archivo que la nueva no",
        ),
        ejecutar("/i", nueva),
        lambda: bien(
            not (PROGRAMA / "solo en la anterior.txt").exists(), "Se quita lo que ya no está"
        ),
        conserva,
        lambda: _instalada_y_funciona(versiones[1]),
    )
    prueba(
        "Volver a una versión más antigua",
        lambda: bien(msi("/i", anterior) == 1603, "Se rechaza"),
        lambda: _instalada_y_funciona(versiones[1]),
    )
    prueba(
        "Instalar otra vez la misma versión, con ventana",
        ejecutar("/i", nueva, ventana=True),
        lambda: _instalada_y_funciona(versiones[1]),
    )
    prueba("Desinstalar", ejecutar("/x", nueva), lambda: _nada(antes))
    for ventana in (False, True):
        como = "con ventana" if ventana else "sin ventana"
        prueba(
            f"Actualizar con la aplicación abierta, {como}",
            ejecutar("/i", anterior),
            lambda v=ventana: _con_ella_abierta(ejecutar("/i", nueva, ventana=v)),
            lambda: _instalada_y_funciona(versiones[1]),
        )
        prueba(
            f"Desinstalar con la aplicación abierta, {como}",
            lambda v=ventana: _con_ella_abierta(ejecutar("/x", nueva, ventana=v)),
            lambda: _nada(antes),
        )
    if fallos:
        raise SystemExit("Han fallado: " + "; ".join(fallos))


def principal() -> int:
    opciones = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    opciones.add_argument("anterior", type=Path, help="con la versión detrás del último guion")
    opciones.add_argument("nueva", type=Path)
    datos = opciones.parse_args()
    probar(datos.anterior.resolve(), datos.nueva.resolve())
    return 0


if __name__ == "__main__":
    sys.exit(principal())
