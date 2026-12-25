"""Exporta un vídeo con el código de la aplicación, en un navegador o en su ventana.

Exporta la demostración y la deja en build/exportacion:

    uv run python herramientas/exportacion.py
    uv run python herramientas/exportacion.py --alto 720 --fps 30 --navegador
    uv run python herramientas/exportacion.py --ffmpeg

Las pruebas usan `exportar`, `unir`, `analizar_video` y `medir_retraso`.
"""

import argparse
import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from fractions import Fraction
from http import HTTPStatus
from pathlib import Path

import numpy as np
import webview
from PIL import Image
from tubos.api.puente import Puente
from tubos.audio.demostracion import crear_audio, crear_escena
from tubos.audio.origenes import Origenes
from tubos.contratos import Escena, EstadoTrabajo, Trabajo
from tubos.errores import ErrorTubos
from tubos.exportacion.destinos import Destinos
from tubos.exportacion.union import MUESTRAS_POR_SEGUNDO, unir_video
from tubos.proyecto import Cierre, Copias
from tubos.rutas import ES_WINDOWS, buscar_programa, raiz
from tubos.servidor import Medios, RegistroArchivos, ServidorLocal
from tubos.servidor.servidor import _Peticion
from tubos.trabajos import GestorTrabajos
from tubos.trabajos.procesos import ejecutar_proceso
from tubos.webview2 import evitar_copia_de_peticiones

DESTINO = Path("build/exportacion")
ANTICIPACION = 2.0
VELO_INICIAL = 0.65
"""El mismo que pone la aplicación, en `motor-animacion/imagen.ts`."""
_ANCHOS = {720: 1280, 1080: 1920}
_COLORES = ("pix_fmt", "color_range", "color_space", "color_transfer", "color_primaries")
_NAVEGADORES = ("google-chrome", "chromium", "chrome", "msedge")


@dataclass
class Resultado:
    informe: dict
    video: Path | None
    restos: list[Path]
    """Lo que queda en las carpetas de medios y de trabajos, aparte del vídeo."""
    maximo_recibido: int
    """Bytes que han llegado a ocupar los archivos durante la exportación."""


@dataclass
class _Vigilante:
    """Espera el informe de la página y mira cuánto va llegando."""

    carpetas: list[Path]
    informe: Path
    maximo: int = 0
    datos: dict | None = None

    def esperar(self, limite: float) -> None:
        fin = time.monotonic() + limite
        while time.monotonic() < fin:
            for archivo in archivos_en(self.carpetas):
                with contextlib.suppress(OSError):
                    self.maximo = max(self.maximo, archivo.stat().st_size)
            try:
                self.datos = json.loads(self.informe.read_text(encoding="utf-8"))
                return
            except (json.JSONDecodeError, FileNotFoundError):
                time.sleep(0.02)


def archivos_en(carpetas: list[Path]) -> list[Path]:
    return [ruta for carpeta in carpetas for ruta in carpeta.rglob("*") if ruta.is_file()]


def atender_puente(servidor: ServidorLocal, puente: Puente) -> None:
    """Atiende `POST puente/<función>`, con los argumentos en JSON.

    En un navegador no hay pywebview, que es quien publica el puente en la aplicación.
    """

    class Peticion(_Peticion):
        def do_POST(self) -> None:
            funcion = (self._autorizar() or "").removeprefix("puente/")
            argumentos = json.loads(self.rfile.read(self._longitud()))
            cuerpo = json.dumps(getattr(puente, funcion)(*argumentos)).encode()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Length", str(len(cuerpo)))
            self.end_headers()
            self.wfile.write(cuerpo)

    servidor._servidor.RequestHandlerClass = Peticion


def compilar_pagina() -> Path:
    """Compila la página de comprobación con el código actual."""
    npm = shutil.which("npm")
    if not npm:
        raise ErrorTubos("falta_npm", "No se encuentra npm.", "Instala Node.js 22 o posterior.")
    orden = [npm, "--prefix", str(raiz() / "frontend"), "run", "build:comprobacion"]
    subprocess.run(orden, check=True, stdout=subprocess.DEVNULL)
    return raiz() / "build" / "comprobacion"


def buscar_navegador() -> str:
    candidatos = [shutil.which(nombre) for nombre in _NAVEGADORES]
    if ES_WINDOWS:
        # Edge viene con Windows y usa el mismo motor que WebView2.
        for variable in ("ProgramFiles(x86)", "ProgramFiles"):
            edge = Path(os.environ.get(variable, "")) / "Microsoft/Edge/Application/msedge.exe"
            candidatos.append(str(edge) if edge.is_file() else None)
    encontrado = next(filter(None, candidatos), None)
    if not encontrado:
        raise ErrorTubos(
            "falta_navegador", "No se encuentra Chrome, Chromium ni Edge.", "Instala uno de ellos."
        )
    return encontrado


def abrir_navegador(direccion: str, esperar: Callable[[], None]) -> None:
    """Abre la página en un navegador sin ventana mientras dura la espera."""
    cerrar = threading.Event()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as perfil:
        orden = [buscar_navegador(), "--headless", "--no-first-run", f"--user-data-dir={perfil}"]
        # Chromium se niega a usar su aislamiento con el usuario root.
        if not ES_WINDOWS and os.geteuid() == 0:
            orden.append("--no-sandbox")
        hilo = threading.Thread(target=ejecutar_proceso, args=([*orden, direccion], cerrar))
        hilo.start()
        try:
            esperar()
        finally:
            cerrar.set()
            hilo.join()


def abrir_ventana(direccion: str, esperar: Callable[[], None], puente: Puente) -> None:
    """Abre la página en la misma ventana que usa la aplicación: WebView2 en Windows."""
    ventana = webview.create_window("Comprobación de la exportación", direccion, js_api=puente)
    evitar_copia_de_peticiones(ventana)

    def cerrar_al_terminar() -> None:
        try:
            esperar()
        finally:
            ventana.destroy()

    webview.start(cerrar_al_terminar, gui="edgechromium" if ES_WINDOWS else None)


def exportar(
    pagina: Path,
    escena: Escena,
    alto: int,
    fps: int,
    carpeta: Path,
    *,
    en_ventana: bool = False,
    cancelar_en: int | None = None,
    sin_webcodecs: bool = False,
    fondo: str = "oscuro",
    imagen: Image.Image | None = None,
    velo: float = VELO_INICIAL,
    limite: float = 120,
) -> Resultado:
    """Exporta la escena en `carpeta` y espera a que termine.

    Se abre en un navegador o, con `en_ventana`, en la ventana de escritorio y con su puente.
    `imagen` se pone detrás de todo.
    Con `sin_webcodecs`, la página no tiene `VideoEncoder` y la aplicación pasa sola a FFmpeg.
    """
    archivos = RegistroArchivos()
    servidor = ServidorLocal(archivos)
    medios = Medios(carpeta / "medios", archivos, servidor)
    informes = Medios(carpeta / "informes", archivos, servidor)
    carpetas = [carpeta / "medios", carpeta / "trabajos"]
    trabajos = GestorTrabajos(carpeta / "trabajos")
    nada = Origenes(lambda carpeta: None)
    copias = Copias(carpeta / "copias")
    cierre = Cierre(lambda: None, lambda: None)
    destinos = Destinos(lambda carpeta, nombre: None)
    puente = Puente(trabajos, medios, destinos, nada, nada, nada, nada, copias, cierre)
    atender_puente(servidor, puente)
    prueba = {
        "escena": escena.model_dump(mode="json"),
        "anticipacion": ANTICIPACION,
        "fondo": fondo,
        "velo": velo if imagen else None,
        "formato": {"ancho": _ANCHOS[alto], "alto": alto, "fps": fps},
        "informe": informes.abrir_recepcion().direccion,
        "puente_por_http": not en_ventana,
        "sin_webcodecs": sin_webcodecs,
        "cancelar_en": cancelar_en,
    }
    datos = carpeta / "datos"
    datos.mkdir()
    (datos / "prueba.json").write_text(json.dumps(prueba), encoding="utf-8")
    if imagen:
        imagen.save(datos / "imagen.png")
    archivos.registrar_carpeta("app", pagina)
    archivos.registrar_carpeta("app", datos)

    informe = next((carpeta / "informes").iterdir())
    vigilante = _Vigilante(carpetas, informe)
    servidor.iniciar()
    try:
        direccion = servidor.url("app/comprobacion/index.html")
        if en_ventana:
            abrir_ventana(direccion, lambda: vigilante.esperar(limite), puente)
        else:
            abrir_navegador(direccion, lambda: vigilante.esperar(limite))
        if vigilante.datos is None:
            raise TimeoutError("La página no ha enviado su informe a tiempo.")
        video = None
        if vigilante.datos["fin"] == "terminado":
            creado = vigilante.datos["video"]
            video = medios.completar_recepcion(creado["id"], creado["tamano"])
        restos = [ruta for ruta in archivos_en(carpetas) if ruta != video]
        return Resultado(vigilante.datos, video, restos, vigilante.maximo)
    finally:
        trabajos.cerrar()
        servidor.detener()


def unir(video: Path, audio: Path, destino: Path, duracion: float, limite: float = 60) -> Trabajo:
    """Une el vídeo y el audio en un trabajo, como la aplicación, y espera a que termine."""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temporal:
        gestor = GestorTrabajos(Path(temporal) / "trabajos")
        try:
            job_id = gestor.iniciar(
                "union",
                lambda contexto: unir_video(
                    contexto,
                    video,
                    audio,
                    anticipacion=ANTICIPACION,
                    duracion=duracion,
                    destino=destino,
                ),
            )
            fin = time.monotonic() + limite
            while (trabajo := gestor.consultar(job_id)).estado in (
                EstadoTrabajo.PENDIENTE,
                EstadoTrabajo.EN_CURSO,
            ):
                if time.monotonic() > fin:
                    raise TimeoutError("La unión no ha terminado a tiempo.")
                time.sleep(0.02)
            return trabajo
        finally:
            gestor.cerrar()


def _analizar_audio(pista: dict | None) -> dict | None:
    if pista is None:
        return None
    return {
        "codec": pista["codec_name"],
        "muestras": int(pista["sample_rate"]),
        "inicio": Fraction(pista["start_pts"]) * Fraction(pista["time_base"]),
        "duracion": Fraction(pista["duration_ts"]) * Fraction(pista["time_base"]),
    }


def decodificar(archivo: Path) -> np.ndarray:
    """El audio como lo oye quien lo reproduce, en un solo canal."""
    orden = [buscar_programa("ffmpeg"), "-v", "error", "-i", archivo, "-map", "0:a:0"]
    formato = ["-ac", "1", "-ar", str(MUESTRAS_POR_SEGUNDO), "-f", "f32le", "-"]
    salida = subprocess.run([*orden, *formato], check=True, capture_output=True)
    return np.frombuffer(salida.stdout, dtype=np.float32)


def medir_retraso(video: Path, audio: Path) -> tuple[float, float]:
    """Segundos que se retrasa en el vídeo el audio original, y cuándo empieza a sonar.

    El primero sale de comparar las dos ondas enteras. El segundo es el instante en
    el que el vídeo supera por primera vez el 5 % de su volumen máximo.
    """
    final, original = decodificar(video), decodificar(audio)
    largo = 2 ** (len(final) + len(original)).bit_length()
    parecido = np.fft.irfft(np.fft.rfft(final, largo) * np.fft.rfft(original, largo).conj(), largo)
    volumen = np.abs(final)
    primero = int(np.argmax(volumen > volumen.max() * 0.05))
    return int(np.argmax(parecido)) / MUESTRAS_POR_SEGUNDO, primero / MUESTRAS_POR_SEGUNDO


def leer_fotograma(video: Path, segundo: float) -> np.ndarray:
    """Lo que se ve en ese segundo del vídeo: filas, columnas y rojo, verde y azul."""
    orden = [buscar_programa("ffmpeg"), "-v", "error", "-ss", f"{max(0, segundo - 0.004):.4f}"]
    orden += [
        "-i",
        video,
        "-frames:v",
        "1",
    ]
    orden += ["-pix_fmt", "rgb24", "-c:v", "png", "-f", "image2pipe", "-"]
    salida = subprocess.run(orden, check=True, capture_output=True, timeout=60)
    return np.asarray(Image.open(io.BytesIO(salida.stdout)).convert("RGB"))


def variedad_del_fondo(fotograma: np.ndarray) -> float:
    """Cuánto cambia el color en el borde de arriba, donde solo hay fondo.

    Sin imagen es liso y no pasa de 1,5 niveles de 255.
    """
    return float(fotograma[2:14].astype(int).std(axis=(0, 1)).max())


def analizar_video(video: Path) -> dict:
    """Lo que FFprobe encuentra al decodificar el vídeo entero."""
    ffmpeg = buscar_programa("ffmpeg")
    ffprobe = ffmpeg.with_name("ffprobe.exe" if ES_WINDOWS else "ffprobe")
    orden = [ffprobe, "-v", "error", "-count_frames", "-show_streams", "-show_frames"]
    salida = subprocess.run(
        [*orden, "-of", "json", video], check=True, capture_output=True, text=True, encoding="utf-8"
    )
    datos = json.loads(salida.stdout)
    pistas = {pista["codec_type"]: pista for pista in datos["streams"]}
    pista = pistas["video"]
    base = Fraction(pista["time_base"])
    return {
        "pistas": [p["codec_type"] for p in datos["streams"]],
        "codec": pista["codec_name"],
        "perfil": pista["profile"],
        "ancho": pista["width"],
        "alto": pista["height"],
        "color": [pista.get(k) for k in _COLORES],
        "fps": Fraction(pista["avg_frame_rate"]),
        "duracion": Fraction(pista["duration_ts"]) * base,
        "fotogramas": int(pista["nb_read_frames"]),
        "tiempos": [f["pts"] * base for f in datos["frames"] if f["media_type"] == "video"],
        "audio": _analizar_audio(pistas.get("audio")),
        "errores": salida.stderr,
    }


def main() -> int:
    opciones = argparse.ArgumentParser(description="Exporta la demostración con su audio.")
    opciones.add_argument("--alto", type=int, choices=_ANCHOS, default=1080)
    opciones.add_argument("--fps", type=int, choices=(30, 60), default=60)
    opciones.add_argument(
        "--navegador", action="store_true", help="usa Chrome o Edge en lugar de la ventana"
    )
    opciones.add_argument(
        "--ffmpeg", action="store_true", help="quita WebCodecs para usar el plan B"
    )
    elegido = opciones.parse_args()

    escena = crear_escena()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temporal:
        resultado = exportar(
            compilar_pagina(),
            escena,
            elegido.alto,
            elegido.fps,
            Path(temporal),
            en_ventana=not elegido.navegador,
            sin_webcodecs=elegido.ffmpeg,
            limite=600,
        )
        print(json.dumps(resultado.informe, ensure_ascii=False, indent=2))
        if not resultado.video:
            return 1
        esperados = int((escena.duracion + ANTICIPACION) * elegido.fps + 1e-6) + 1
        audio = Path(temporal) / "demostracion.wav"
        crear_audio(audio)
        DESTINO.mkdir(parents=True, exist_ok=True)
        via = resultado.informe["vias"][-1]
        destino = (DESTINO / f"demostracion-{elegido.alto}p{elegido.fps}-{via}.mp4").resolve()
        inicio = time.monotonic()
        union = unir(resultado.video, audio, destino, esperados / elegido.fps)
        if union.error:
            print(union.error.mensaje, union.error.solucion, file=sys.stderr)
            return 1
        print(f"Segundos para unir el audio: {time.monotonic() - inicio:.1f}")
        retraso, primer_golpe = medir_retraso(destino, audio)

    analisis = analizar_video(destino)
    tiempos = analisis.pop("tiempos")
    exacto = tiempos == [Fraction(n, elegido.fps) for n in range(esperados)]
    a_tiempo = abs(retraso - ANTICIPACION) < 0.001 and abs(primer_golpe - ANTICIPACION) < 0.01
    for nombre, valor in analisis.items():
        print(f"{nombre}: {valor}")
    print(f"Fotogramas esperados: {esperados}. {'Correcto' if exacto else 'NO COINCIDEN'}.")
    print(
        f"Retraso del audio: {retraso:.4f} s. Primer golpe: {primer_golpe:.4f} s. "
        f"{'Correcto' if a_tiempo else f'DEBERÍAN SER {ANTICIPACION} s'}."
    )
    print(f"Vídeo en {destino}")
    return 0 if exacto and a_tiempo and analisis["pistas"] == ["video", "audio"] else 1


if __name__ == "__main__":
    sys.exit(main())
