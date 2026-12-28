"""Usa la aplicación empaquetada como un usuario y comprueba lo que hace. Solo en Windows.

    uv run python herramientas/recorrido.py build\\paquete\\TubosAlCompas\\TubosAlCompas.exe

También sirve su acceso directo. Importa una canción, la transporta, la guarda y la exporta
en vídeo con una imagen de fondo, con los diálogos de Windows y en una carpeta con espacios y
tildes. Exporta las notas a un archivo MIDI y las vuelve a importar. Guarda el proyecto, termina
la aplicación a la fuerza con cambios sin guardar y los recupera. Antes cierra la ventana a
mitad de un transporte. Al final crea de principio a fin el vídeo de otra canción y mide si va
con la música. Termina con error si algo no sale bien.
"""

import argparse
import contextlib
import hashlib
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import winreg
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import psutil
import ventanas
from escena_larga import crear_cancion
from exportacion import analizar_video, leer_fotograma, variedad_del_fondo
from imagenes_de_prueba import crear_imagen
from pantalla import Pagina, conectar
from principio_a_fin import FONDO_MINIMO, MELODIA, VECES, Elegir, crear_proyecto, exportar_proyecto
from tubos.rutas import buscar_programa, carpeta_datos
from verificar_sincronia import describir

NOMBRE = "TubosAlCompas.exe"
_DIRECTIVA = r"SOFTWARE\Policies\Microsoft\Edge\WebView2\AdditionalBrowserArguments"
_EXTERNOS = ("ffmpeg.exe", "rubberband.exe", "ffprobe.exe")


def bien(condicion: object, mensaje: str) -> None:
    if not condicion:
        raise AssertionError(f"NO se cumple: {mensaje}")
    print(f"Bien: {mensaje}", flush=True)


def _puerto_libre() -> int:
    with socket.socket() as enchufe:
        enchufe.bind(("127.0.0.1", 0))
        return enchufe.getsockname()[1]


def abiertas() -> list[psutil.Process]:
    """Las copias de la aplicación que hay en marcha."""
    encontradas = []
    for proceso in psutil.process_iter(["name"]):
        if proceso.info["name"] == NOMBRE:
            encontradas.append(proceso)
    return encontradas


def lanzar(ruta: Path, *argumentos: str, **entorno: str) -> psutil.Process:
    """La abre como el Explorador: no es un proceso hijo y puede ser un acceso directo.

    En el PATH solo está Windows: ni Python, ni Node, ni los programas externos.
    """
    antes = os.environ.copy()
    windows = os.environ["SYSTEMROOT"]
    try:
        for nombre in list(os.environ):
            if nombre.upper().startswith(("PYTHON", "UV_", "VIRTUAL_ENV", "NODE")):
                del os.environ[nombre]
        os.environ.update({"PATH": rf"{windows}\System32;{windows}", **entorno})
        os.startfile(ruta, arguments=subprocess.list2cmdline(argumentos))
    finally:
        os.environ.clear()
        os.environ.update(antes)
    fin = time.monotonic() + 30
    while not (procesos := abiertas()):
        if time.monotonic() > fin:
            raise TimeoutError(f"{ruta} no se ha abierto")
        time.sleep(0.05)
    return procesos[0]


@contextmanager
def _depuracion(puerto: int) -> Iterator[dict[str, str]]:
    """Hace que WebView2 abra el puerto. Da las variables que hay que añadir.

    Si se es administrador, WebView2 no hace caso de la variable, pero sí del registro.
    """
    argumento = f"--remote-debugging-port={puerto}"
    clave = None
    with contextlib.suppress(PermissionError):
        clave = winreg.CreateKey(winreg.HKEY_LOCAL_MACHINE, _DIRECTIVA)
        winreg.SetValueEx(clave, NOMBRE, 0, winreg.REG_SZ, argumento)
    try:
        yield {"WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS": argumento}
    finally:
        if clave:
            winreg.DeleteValue(clave, NOMBRE)
            clave.Close()


def _contar_que_hay(proceso: psutil.Process) -> None:
    print("Ventanas:", [ventanas.leer_aviso(v) for v in ventanas.ventanas(proceso.pid)])
    for hijo in proceso.children(recursive=True):
        print(" ", " ".join(hijo.cmdline())[:500])


@contextmanager
def aplicacion(ruta: Path) -> Iterator[tuple[psutil.Process, Pagina]]:
    puerto = _puerto_libre()
    with _depuracion(puerto) as entorno:
        proceso = lanzar(ruta, **entorno)
        try:
            with conectar(puerto, 60) as pagina:
                pagina.esperar_texto("Versión")
                yield proceso, pagina
        except TimeoutError:
            with contextlib.suppress(psutil.Error):
                _contar_que_hay(proceso)
            raise
        finally:
            with contextlib.suppress(psutil.Error):
                for hijo in [*proceso.children(recursive=True), proceso]:
                    with contextlib.suppress(psutil.Error):
                        hijo.kill()


class Vigilante:
    """Anota de dónde salen los programas externos que se ejecutan."""

    def __init__(self, proceso: psutil.Process) -> None:
        self.usados: set[str] = set()
        self._proceso = proceso
        self._parar = threading.Event()
        self._hilo = threading.Thread(target=self._vigilar, daemon=True)

    def __enter__(self) -> "Vigilante":
        self._hilo.start()
        return self

    def __exit__(self, *_) -> None:
        self._parar.set()
        self._hilo.join()

    def _vigilar(self) -> None:
        while not self._parar.wait(0.01):
            with contextlib.suppress(psutil.Error):
                for hijo in self._proceso.children():
                    with contextlib.suppress(psutil.Error):
                        if hijo.name().lower() in _EXTERNOS:
                            self.usados.add(hijo.exe())


def cerrar(proceso: psutil.Process) -> None:
    hijos = proceso.children(recursive=True)
    ventanas.cerrar_ventana(proceso.pid)
    proceso.wait(timeout=30)
    _, vivos = psutil.wait_procs(hijos, timeout=15)
    bien(not vivos, f"Al cerrar no queda ningún proceso {vivos or ''}")


def _licencias(carpeta: Path) -> None:
    """La de Python incluye las de las bibliotecas que trae en Windows."""
    texto = "".join(
        ruta.read_text("utf-8", "replace") for ruta in (carpeta / "licencias/Python").iterdir()
    ).lower()
    faltan = [x for x in ("openssl", "libffi", "bzip2", "expat", "microsoft") if x not in texto]
    bien(not faltan, f"La licencia de Python habla de sus bibliotecas {faltan or ''}")
    bien(not (carpeta / "_internal/psutil").exists(), "No va nada de las herramientas")


def _esperar_copia(copias: Path, anterior: float = 0) -> float:
    """Espera a que haya una copia automática más nueva y da su fecha."""
    fin = time.monotonic() + 30
    while time.monotonic() < fin:
        for datos in copias.glob("copia-*/copia.json"):
            with contextlib.suppress(OSError):
                if (fecha := datos.stat().st_mtime) > anterior:
                    return fecha
        time.sleep(0.1)
    raise TimeoutError("No se ha hecho la copia automática")


_DIBUJO = "document.querySelector('.reproductor canvas').toDataURL()"


def _recuperar(ruta: Path, archivo: Path, imagen: Path, dibujo: str) -> None:
    """Abre un proyecto, termina a la fuerza con cambios y comprueba que vuelven.

    `dibujo` es lo que se veía al guardarlo. El archivo de la imagen ya no existe.
    """
    copias = carpeta_datos() / "copias"
    with aplicacion(ruta) as (proceso, pagina):
        pagina.pulsar("Abrir proyecto…")
        ventanas.elegir_archivo(proceso.pid, str(archivo))
        pagina.esperar_texto(f"{archivo.name}: guardado", 180)
        bien("Transportada (+2" in pagina.texto(), "Abre el proyecto, con su tono")
        bien(imagen.name in pagina.texto(), "Con su imagen, aunque ya no exista el archivo")
        pagina.esperar(f"{_DIBUJO} === {json.dumps(dibujo)}")
        bien(True, "Se ve exactamente igual que al guardarlo")
        pagina.pulsar("Blanco")
        pagina.pulsar("Aclarar la imagen")
        pagina.esperar_texto("50 %")
        inicio = time.monotonic()
        _esperar_copia(copias)
        bien(True, f"Hace la copia a los {time.monotonic() - inicio:.0f} s del cambio")
        proceso.kill()
        proceso.wait(timeout=30)
    # Lo temporal de la que se ha terminado. Las demás ya se han cerrado.
    for sesion in (carpeta_datos() / "temporales").iterdir():
        shutil.rmtree(sesion, ignore_errors=True)
    with aplicacion(ruta) as (proceso, pagina):
        pagina.esperar_texto("se cerró con cambios sin guardar")
        pagina.pulsar("Recuperar")
        pagina.esperar_texto(f"{archivo.name}: hay cambios sin guardar", 180)
        blanco = "document.querySelector('[name=fondo]:checked').parentNode.innerText"
        bien(pagina.evaluar(blanco).strip() == "Blanco", "Recupera lo que no se guardó")
        textos = pagina.texto()
        bien(imagen.name in textos and "50 %" in textos, "Y la imagen, con su último ajuste")
        ventanas.cerrar_ventana(proceso.pid)
        pagina.esperar_texto("Hay cambios sin guardar")
        pagina.pulsar("Cancelar", dentro="dialog")
        time.sleep(1)
        bien(proceso.is_running(), "Al cerrar con cambios pregunta, y se puede seguir")
        antes = archivo.read_bytes()
        ventanas.cerrar_ventana(proceso.pid)
        pagina.esperar("document.querySelector('dialog[open]') !== null")
        pagina.pulsar("Guardar y seguir")
        proceso.wait(timeout=60)
        bien(archivo.read_bytes() != antes, "Al cerrar se puede guardar")
    quedan = list(copias.iterdir()) if copias.is_dir() else []
    bien(quedan == [], f"No quedan copias de lo ya guardado {quedan or ''}")


def _imagen(proceso: psutil.Process, pagina: Pagina, carpeta: Path) -> Path:
    """Pone una imagen de fondo. Antes elige un archivo que no lo es."""
    falsa = carpeta / "Falsa.png"
    falsa.write_text("Esto no es una imagen.")
    pagina.pulsar("Elegir imagen…")
    ventanas.elegir_archivo(proceso.pid, str(falsa))
    pagina.esperar_texto("«Falsa.png» no es una imagen")
    falsa.unlink()
    foto = carpeta / "Mi foto de niño.jpg"
    # Como la de un móvil: 12 millones de píxeles.
    crear_imagen("detalle", 4000, 3000).save(foto, quality=90)
    pagina.pulsar("Elegir imagen…")
    ventanas.elegir_archivo(proceso.pid, str(foto))
    inicio = time.monotonic()
    pagina.esperar_texto(foto.name)
    pagina.esperar("!document.querySelector('.imagen progress')")
    bien(pagina.esta("Quitar imagen"), f"Pone una foto en {time.monotonic() - inicio:.1f} s")
    return foto


def _midi(proceso: psutil.Process, pagina: Pagina, carpeta: Path) -> Path:
    """Escribe unas notas, las exporta y las vuelve a importar."""
    pagina.escribir("Pulsos por minuto", "97,3")
    pagina.esperar("document.querySelector('.piano-roll canvas')?.height > 300")
    pagina.evaluar("document.querySelector('.piano-roll').focus()")
    for i in range(3):
        pagina.teclear("Enter")
        pagina.esperar_texto(f"{i + 1} nota")
        pagina.teclear("Escape")
        pagina.teclear("ArrowRight", 2)
        pagina.teclear("ArrowUp")
    melodia = carpeta / "Notas de mi niño.mid"
    pagina.pulsar("Exportar MIDI…")
    ventanas.elegir_archivo(proceso.pid, str(melodia))
    pagina.esperar_texto("Exportadas 3 notas")
    bien(melodia.read_bytes().startswith(b"MThd"), "Exporta las notas a un archivo MIDI")
    malo = carpeta / "Dañado.mid"
    malo.write_bytes(melodia.read_bytes()[:-20])
    pagina.pulsar("Importar MIDI…")
    ventanas.elegir_archivo(proceso.pid, str(malo))
    pagina.esperar_texto("«Dañado.mid» está dañado o incompleto.")
    malo.unlink()
    bien("3 notas." in pagina.texto(), "Un MIDI dañado se explica y no cambia las notas")
    pagina.pulsar("Importar MIDI…")
    ventanas.elegir_archivo(proceso.pid, str(melodia))
    pagina.esperar_texto("Se importan 3 notas.")
    pagina.pulsar("Añadir")
    pagina.esperar_texto("3 notas sustituyen a otras que ya había")
    bien("3 notas." in pagina.texto(), "Al importarlas caen justo encima de las que había")
    return melodia


def _guardados(pagina: Pagina) -> list[str]:
    return pagina.evaluar("[...document.querySelectorAll('.guardado')].map(x => x.innerText)")


def _de_principio_a_fin(ruta: Path, carpeta: Path) -> None:
    """El vídeo de una canción propia, en dos días: entre medias se cierra la aplicación."""
    clase = carpeta / "Vídeos de la señorita Begoña"
    clase.mkdir()

    @contextmanager
    def abierta() -> Iterator[tuple[Pagina, Elegir]]:
        with aplicacion(ruta) as (proceso, pagina):

            def elegir(boton: str, archivo: Path) -> None:
                pagina.pulsar(boton)
                ventanas.elegir_archivo(proceso.pid, str(archivo))

            yield pagina, elegir
            bien(pagina.errores == [], f"No hay errores en la página {pagina.errores or ''}")
            cerrar(proceso)

    with abierta() as (pagina, elegir):
        inicio = time.monotonic()
        proyecto = crear_proyecto(pagina, elegir, clase)
        bien(True, f"Crea un proyecto entero en {time.monotonic() - inicio:.0f} s")
    with abierta() as (pagina, elegir):
        inicio = time.monotonic()
        video = exportar_proyecto(pagina, elegir, proyecto)
        bien(True, f"Otro día lo abre y lo exporta a 1080p60 en {time.monotonic() - inicio:.0f} s")
    print(describir(video.medida))
    bien(not video.medida.fallos, "El vídeo va con la música")
    bien(len(video.medida.desfases) == len(MELODIA) * VECES, "Están todas las notas")
    bien(abs(video.segundos - video.previstos) < 0.02, f"Dura {video.segundos:.2f} s")
    bien(video.variedad > FONDO_MINIMO, f"Lleva la foto: varía {video.variedad:.0f} niveles")
    esperados = {proyecto, proyecto.with_suffix(".mp4")}
    bien(set(clase.iterdir()) == esperados, "Solo quedan el proyecto y el vídeo")


def recorrer(ruta: Path, carpeta: Path) -> None:
    musica = carpeta / "Música de 3.º año, José"
    musica.mkdir()
    base = musica / "base.wav"
    crear_cancion(60).crear_audio(base)
    cancion = musica / "¡Qué niño! ñandú.mp3"
    orden = [buscar_programa("ffmpeg"), "-v", "error", "-i", base, "-b:a", "256k", cancion]
    subprocess.run(orden, check=True, timeout=60)
    resumen = hashlib.sha256(cancion.read_bytes()).hexdigest()
    registro = carpeta_datos() / "tubos.log"
    anotado = registro.stat().st_size if registro.is_file() else 0

    with aplicacion(ruta) as (proceso, pagina), Vigilante(proceso) as vigilante:
        propia = Path(proceso.exe()).parent
        print(f"Abierta desde {propia}. {pagina.texto().splitlines()[2]}")
        _licencias(propia)
        pagina.pulsar("Comprobar programas")
        pagina.esperar_texto("versión 9.1")
        pagina.esperar_texto("versión 4.0.0")

        pagina.pulsar("Nuevo proyecto…")
        pagina.pulsar("Elegir canción…")
        ventanas.elegir_archivo(proceso.pid, None)
        pagina.pulsar("Elegir canción…")
        ventanas.elegir_archivo(proceso.pid, str(cancion))
        pagina.pulsar("Crear proyecto")
        pagina.esperar("!document.querySelector('dialog[open]')", 60)
        pagina.esperar_texto(cancion.stem)
        pagina.esperar_texto("Reproducir")
        bien(True, "Importa un MP3 elegido en el diálogo de Windows")
        # Pasa de 97 a 113 a la mitad.
        pagina.esperar_texto("El tempo de esta canción parece cambiar")
        bien(True, "Avisa de que la canción no tiene un tempo fijo")

        for calidad in ("Rápida", "Fina, conservando el timbre", "Fina"):
            pagina.fijar_tono(2)
            pagina.pulsar(calidad)
            inicio = time.monotonic()
            pagina.pulsar("Transportar")
            pagina.esperar("!document.querySelector('progress')", 180)
            bien(
                "Transportada (+2" in pagina.texto() and not pagina.evaluar(
                    "document.querySelectorAll('.aviso').length"
                ),
                f"Transporta un minuto con «{calidad}» en {time.monotonic() - inicio:.1f} s",
            )  # fmt: skip
        pagina.pulsar("Reproducir")
        pagina.esperar_texto("0:03 /")
        pagina.pulsar("Original")
        pagina.esperar_texto("0:05 /")
        pagina.pulsar("Transportada")
        pagina.pulsar("Detener")
        bien(True, "Reproduce y compara")

        audio = musica / "Transportada de mi niño (+2).wav"
        pagina.pulsar("Guardar el audio transportado…")
        ventanas.elegir_archivo(proceso.pid, str(audio))
        pagina.esperar_texto("Audio guardado")
        bien(audio.is_file(), f"Guarda donde se ha elegido: {_guardados(pagina)}")
        minimo = 60 * 48_000 * 4
        bien(audio.stat().st_size >= minimo, f"Guarda el audio, de {audio.stat().st_size} bytes")

        foto = _imagen(proceso, pagina, musica)
        de_la_foto = foto.read_bytes()
        pagina.pulsar("720p")
        pagina.pulsar("30")
        video = musica / "Vídeo de mi niño.mp4"
        inicio = time.monotonic()
        pagina.pulsar("Exportar vídeo…")
        ventanas.elegir_archivo(proceso.pid, str(video))
        pagina.esperar_texto("Vídeo guardado", 300)
        tardado = time.monotonic() - inicio
        analisis = analizar_video(video)
        bien(
            analisis["pistas"] == ["video", "audio"] and analisis["alto"] == 720,
            f"Exporta un vídeo de {float(analisis['duracion']):.1f} s en {tardado:.0f} s",
        )
        variedad = variedad_del_fondo(leer_fotograma(video, 1))
        bien(variedad > 8, f"El vídeo lleva la imagen: su fondo varía {variedad:.0f} niveles")
        melodia = _midi(proceso, pagina, musica)
        proyecto = musica / "Proyecto de mi niño.tubos"
        pagina.pulsar("Detener")
        dibujo = pagina.evaluar(_DIBUJO)
        pagina.pulsar("Guardar…")
        ventanas.elegir_archivo(proceso.pid, str(proyecto))
        pagina.esperar_texto(f"{proyecto.name}: guardado", 60)
        bien(proyecto.is_file(), f"Guarda el proyecto, de {proyecto.stat().st_size} bytes")
        pagina.pulsar("Abrir la demostración")
        pagina.esperar_texto("Himno de la alegría")
        pagina.esperar("!document.querySelector('progress')")
        bien(cancion.stem not in pagina.texto(), "La demostración sustituye a la canción")
        bien(pagina.errores == [], f"No hay errores en la página {pagina.errores or ''}")

        # Se cierra con Rubber Band en marcha.
        pagina.fijar_tono(-5)
        pagina.pulsar("Transportar")
        fin = time.monotonic() + 30
        while not any(h.name() == "rubberband.exe" for h in proceso.children()):
            if time.monotonic() > fin:
                raise TimeoutError("Rubber Band no ha empezado")
            time.sleep(0.01)
        cerrar(proceso)

    usados = {Path(programa) for programa in vigilante.usados}
    nombres = {programa.name for programa in usados}
    bien({"ffmpeg.exe", "rubberband.exe"} == nombres, f"Usa FFmpeg y Rubber Band: {nombres}")
    bien(all(p.is_relative_to(propia) for p in usados), "Son los suyos, no los del sistema")
    bien(hashlib.sha256(cancion.read_bytes()).hexdigest() == resumen, "El original no cambia")
    bien(foto.read_bytes() == de_la_foto, "La foto tampoco")
    esperados = {base, cancion, audio, video, melodia, proyecto, foto}
    bien(set(musica.iterdir()) == esperados, "No deja archivos junto a los guardados")
    sesiones = list((carpeta_datos() / "temporales").iterdir())
    bien(sesiones == [], f"No deja temporales al cerrar {sesiones or ''}")
    if registro.is_file():
        nuevo = registro.read_bytes()[anotado:].decode("utf-8", "replace")
        bien(not nuevo.strip(), f"No anota fallos en el registro\n{nuevo}")
    foto.unlink()
    _recuperar(ruta, proyecto, foto, dibujo)
    _de_principio_a_fin(ruta, carpeta)


def principal() -> int:
    opciones = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    opciones.add_argument("ejecutable", type=Path)
    ruta = opciones.parse_args().ejecutable.resolve()
    if abiertas():
        raise SystemExit("Cierra antes la aplicación.")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as nombre:
        recorrer(ruta, Path(nombre))
    return 0


if __name__ == "__main__":
    sys.exit(principal())
