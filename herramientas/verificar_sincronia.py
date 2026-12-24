"""Mide en un MP4 terminado si el destello de los tubos coincide con el golpe de audio.

    uv run python herramientas/verificar_sincronia.py build/exportacion/medida-1080p60-ffmpeg.mp4

No usa la escena: decodifica la imagen y el sonido y busca los golpes en cada uno, con los
tiempos que lleva cada pista. Termina con 0 si el vídeo cumple y con 1 si no.

Desfase de un golpe = instante de la imagen - instante del sonido. Es positivo si la imagen
llega después.

Redondeo: un golpe en `t` se ve en el primer fotograma cuyo instante es `t` o posterior. Un
vídeo perfecto tiene por eso desfases de 0 a un fotograma, y no todos 0. No se descuenta: el
máximo se compara tal cual con un fotograma.

Solo se miden los golpes separados al menos medio segundo de los demás. Sirve con el sonido
sintetizado de la aplicación, cuyo impacto se distingue por ser muy agudo. No sirve con una
grabación.
"""

import argparse
import re
import subprocess
import sys
import tempfile
import threading
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from tubos.audio.sintesis import TUBO, Sonido, sintetizar
from tubos.instrumentos.tubos import tubos_diatonicos
from tubos.musica.tempo import TICKS_POR_NEGRA, CambioTempo, MapaTempo
from tubos.rutas import buscar_programa

MUESTRAS_POR_SEGUNDO = 48_000
SEPARACION = 0.5
"""Segundos que debe haber entre un golpe y los demás para medirlo."""
_MINIMO_DE_GOLPES = 3

# Zona de los tubos que se mira, en 1080p: por debajo del nombre y dentro del más corto.
# Las medidas son las de frontend/src/motor-animacion/disposicion.ts.
_FRANJA_Y, _FRANJA_ALTO = 752, 48
_MARGEN_TUBOS = 120
_MITAD_DE_TUBO = 60
_CAMBIO_MINIMO = 15
"""Niveles de 255 que cambia un tubo al encenderse, como poco."""

_BANDA_DEL_IMPACTO = (3000, 8000)
_PARECIDO_MINIMO = 1e-3
_ENTRE_SONIDOS = MUESTRAS_POR_SEGUNDO * 30 // 1000

_BASE = re.compile(r"config in time_base: (\d+)/(\d+)")
_TIEMPO = re.compile(r"\bn: *\d+ +pts: *(-?\d+) ")


class NoSePuedeMedir(Exception):
    """En el vídeo no hay suficientes golpes que comparar."""


@dataclass(frozen=True)
class Medida:
    """Los tiempos están en segundos."""

    fotograma: float
    instantes: np.ndarray
    """Cuándo suena cada golpe medido."""
    desfases: np.ndarray
    sin_sonido: list[float]
    """Destellos separados de los demás en los que no se oye un golpe, o se oyen varios."""
    deriva: float
    """Cuánto cambia el desfase del primer golpe al último, según la recta que mejor los sigue."""
    margen_deriva: float
    """Hasta aquí, la deriva no se distingue del redondeo a fotogramas."""

    @property
    def inicial(self) -> float:
        return float(self.desfases[0])

    @property
    def final(self) -> float:
        return float(self.desfases[-1])

    @property
    def maximo(self) -> float:
        """El mayor, sin contar el signo."""
        return float(np.abs(self.desfases).max())

    @property
    def fallos(self) -> list[str]:
        fallos = []
        if self.sin_sonido:
            lista = ", ".join(f"{t:.2f}" for t in self.sin_sonido[:5])
            fallos.append(f"destellos sin su sonido: {len(self.sin_sonido)} (primeros: {lista} s)")
        if self.maximo > self.fotograma:
            fallos.append("el desfase máximo pasa de un fotograma")
        if abs(self.deriva) > self.margen_deriva:
            fallos.append("hay deriva")
        return fallos


def _leer(orden: list[str | Path], errores: Path, limite: float, tamano: int):
    """Da la salida del programa en bloques de `tamano` bytes, sin guardarla entera."""
    with errores.open("wb") as salida_de_errores:
        proceso = subprocess.Popen(orden, stdout=subprocess.PIPE, stderr=salida_de_errores)
        # Si FFmpeg se bloquea, terminarlo acaba también con la lectura.
        reloj = threading.Timer(limite, proceso.kill)
        reloj.start()
        try:
            while bloque := proceso.stdout.read(tamano):
                yield bloque
            codigo = proceso.wait()
        finally:
            reloj.cancel()
            proceso.kill()
            proceso.wait()
            proceso.stdout.close()
    if codigo != 0:
        final = errores.read_text(encoding="utf-8", errors="replace")[-500:]
        raise RuntimeError(f"FFmpeg ha terminado con el código {codigo}: {final}")


def _orden(video: Path, nivel: str, *argumentos: str) -> list[str | Path]:
    # Con -copyts, las dos pistas conservan los tiempos del archivo y se pueden comparar.
    inicio = [buscar_programa("ffmpeg"), "-hide_banner", "-nostdin", "-nostats", "-v", nivel]
    return [*inicio, "-copyts", "-i", video, *argumentos, "-"]


def _ancho_y_alto(video: Path, errores: Path, limite: float) -> tuple[int, int]:
    argumentos = ("-map", "0:v:0", "-frames:v", "1", "-f", "yuv4mpegpipe")
    cabecera = b"".join(_leer(_orden(video, "error", *argumentos), errores, limite, 1 << 16))
    campos = cabecera.split(b"\n", 1)[0].decode().split()
    ancho, alto = (int(next(c for c in campos if c[0] == letra)[1:]) for letra in "WH")
    return ancho, alto


def leer_tubos(video: Path, limite: float = 1200) -> tuple[np.ndarray, np.ndarray]:
    """El instante de cada fotograma y el color (Y, U, V) que tiene en él cada tubo."""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temporal:
        errores = Path(temporal) / "ffmpeg.txt"
        ancho, alto = _ancho_y_alto(video, errores, limite)
        escala = alto / 1080
        arriba, filas = (round(valor * escala / 2) * 2 for valor in (_FRANJA_Y, _FRANJA_ALTO))
        cantidad = len(tubos_diatonicos())
        paso = (ancho - 2 * _MARGEN_TUBOS * escala) / cantidad
        centros = [_MARGEN_TUBOS * escala + paso * (i + 0.5) for i in range(cantidad)]
        lados = [
            (int((c - _MITAD_DE_TUBO * escala) / 2), int((c + _MITAD_DE_TUBO * escala) / 2))
            for c in centros
        ]
        # Solo sale de FFmpeg la franja de los tubos, unos 140 kB por fotograma a 1080p.
        filtros = f"crop={ancho}:{filas}:0:{arriba},format=yuv420p|yuvj420p,showinfo=checksum=0"
        orden = _orden(
            *(video, "info", "-map", "0:v:0", "-vf", filtros),
            *("-fps_mode", "passthrough", "-f", "rawvideo"),
        )
        luz = ancho * filas
        colores = []
        for bloque in _leer(orden, errores, limite, luz * 3 // 2):
            datos = np.frombuffer(bloque, np.uint8)
            y = datos[:luz].reshape(filas, ancho).mean(axis=0)
            u, v = datos[luz:].reshape(2, filas // 2, ancho // 2).mean(axis=1)
            colores.append(
                [(y[2 * a : 2 * b].mean(), u[a:b].mean(), v[a:b].mean()) for a, b in lados]
            )
        informe = errores.read_text(encoding="utf-8", errors="replace")
    numerador, denominador = map(int, _BASE.search(informe).groups())
    tiempos = np.array([int(pts) for pts in _TIEMPO.findall(informe)]) * numerador / denominador
    if len(tiempos) != len(colores):
        raise RuntimeError(f"Hay {len(colores)} fotogramas y {len(tiempos)} tiempos.")
    return tiempos, np.array(colores)


def buscar_destellos(tiempos: np.ndarray, colores: np.ndarray) -> np.ndarray:
    """Instantes en los que se enciende algún tubo. Un acorde cuenta una vez."""
    # Un tubo está apagado la mayor parte del tiempo: ese es su color de reposo.
    cambio = np.linalg.norm(colores - np.median(colores, axis=0), axis=2)
    mayor = cambio.max(axis=0)
    # Al encenderse cambia de golpe; al apagarse baja poco a poco.
    saltos = np.diff(cambio, axis=0) > np.maximum(mayor * 0.25, _CAMBIO_MINIMO / 2)
    encendidos = np.flatnonzero((saltos & (mayor >= _CAMBIO_MINIMO)).any(axis=1)) + 1
    # Si el cambio ocupa dos fotogramas seguidos, el destello empieza en el primero.
    primeros = np.diff(encendidos, prepend=-2) > 1
    return tiempos[encendidos[primeros]]


def leer_sonido(video: Path, limite: float = 300) -> np.ndarray:
    """El sonido en un canal, desde el instante 0."""
    # Rellena con silencio lo que falte si la pista no empieza en 0.
    filtros = f"aresample={MUESTRAS_POR_SEGUNDO}:async=1:first_pts=0"
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temporal:
        argumentos = ("-map", "0:a:0", "-af", filtros, "-ac", "1", "-f", "f32le")
        orden = _orden(video, "error", *argumentos)
        bloques = _leer(orden, Path(temporal) / "ffmpeg.txt", limite, 1 << 20)
        return np.frombuffer(b"".join(bloques), dtype=np.float32)


def _impacto_del_tubo() -> np.ndarray:
    """La forma del impacto: los primeros 10 ms de un golpe de la aplicación, él solo."""
    golpe = sintetizar(
        [Sonido(0, TICKS_POR_NEGRA, 60, TUBO)], MapaTempo([CambioTempo(0, 60)]), TICKS_POR_NEGRA
    )
    return golpe[: MUESTRAS_POR_SEGUNDO // 100] / 32768


def buscar_sonidos(sonido: np.ndarray) -> np.ndarray:
    """Instantes en los que empieza un golpe de audio.

    Son los puntos en los que mejor encaja la forma del impacto. Buscar cuándo empieza a oírse
    algo no basta: la compresión adelanta hasta 3 ms una parte del ruido.
    """
    impacto = _impacto_del_tubo()
    largo = 2 ** (len(sonido) + len(impacto)).bit_length()
    espectro = np.fft.rfft(sonido, largo) * np.fft.rfft(impacto, largo).conj()
    # Solo lo agudo: las notas quedan por debajo, y arriba la compresión inventa el ruido.
    corte_bajo, corte_alto = (f * largo // MUESTRAS_POR_SEGUNDO for f in _BANDA_DEL_IMPACTO)
    espectro[:corte_bajo] = 0
    espectro[corte_alto:] = 0
    parecido = np.fft.irfft(espectro, largo)[: len(sonido)]
    if not parecido.max(initial=0) > _PARECIDO_MINIMO:
        return np.array([])
    # Un acorde de tres notas suena tres veces más fuerte que un golpe solo.
    fuertes = np.flatnonzero(parecido > parecido.max() * 0.1)
    cortes = np.flatnonzero(np.diff(fuertes) > _ENTRE_SONIDOS) + 1
    grupos = np.split(fuertes, cortes)
    return np.array([g[np.argmax(parecido[g])] for g in grupos]) / MUESTRAS_POR_SEGUNDO


def _recta(instantes: np.ndarray, desfases: np.ndarray) -> tuple[float, float]:
    """La deriva entre el primer y el último golpe, y lo que puede deberse al redondeo."""
    centrados = instantes - instantes.mean()
    pendiente = (centrados @ desfases) / (centrados @ centrados)
    restos = desfases - desfases.mean() - pendiente * centrados
    error = np.sqrt((restos @ restos) / (len(restos) - 2) / (centrados @ centrados))
    duracion = instantes[-1] - instantes[0]
    # Tres veces el error típico. Por debajo de 1 ms no se puede afinar con el audio.
    return float(pendiente * duracion), float(max(0.001, 3 * error * duracion))


def comparar(tiempos: np.ndarray, destellos: np.ndarray, sonidos: np.ndarray) -> Medida:
    distancias = np.diff(destellos, prepend=-np.inf, append=np.inf)
    sueltos = destellos[(distancias[:-1] >= SEPARACION) & (distancias[1:] >= SEPARACION)]
    instantes, desfases, sin_sonido = [], [], []
    for destello in sueltos:
        cercanos = sonidos[np.abs(sonidos - destello) < SEPARACION / 2]
        if len(cercanos) == 1:
            instantes.append(cercanos[0])
            desfases.append(destello - cercanos[0])
        else:
            sin_sonido.append(float(destello))
    if len(instantes) < _MINIMO_DE_GOLPES:
        raise NoSePuedeMedir(
            f"Solo {len(instantes)} golpes se ven y se oyen separados de los demás: hacen falta "
            f"{_MINIMO_DE_GOLPES}. Destellos: {len(destellos)}. Sonidos: {len(sonidos)}."
        )
    instantes, desfases = np.array(instantes), np.array(desfases)
    fotograma = float(tiempos[-1] - tiempos[0]) / (len(tiempos) - 1)
    deriva = _recta(instantes, desfases)
    return Medida(fotograma, instantes, desfases, sin_sonido, *deriva)


def verificar(video: Path) -> Medida:
    tiempos, colores = leer_tubos(video)
    return comparar(tiempos, buscar_destellos(tiempos, colores), buscar_sonidos(leer_sonido(video)))


def describir(medida: Medida) -> str:
    def ms(segundos: float) -> str:
        return f"{segundos * 1000:.1f} ms".replace(".", ",")

    minutos = medida.instantes[-1] - medida.instantes[0]
    lineas = [
        f"Golpes medidos: {len(medida.desfases)}, a lo largo de {minutos:.0f} s",
        f"Desfase inicial: {ms(medida.inicial)}",
        f"Desfase final: {ms(medida.final)}",
        f"Desfase máximo: {ms(medida.maximo)} (límite, un fotograma: {ms(medida.fotograma)})",
        f"Desfase medio: {ms(medida.desfases.mean())}, entre {ms(medida.desfases.min())} "
        f"y {ms(medida.desfases.max())}",
        f"Deriva: {ms(medida.deriva)} en todo el vídeo "
        f"(hasta {ms(medida.margen_deriva)} no se distingue del redondeo)",
        f"NO CUMPLE: {'; '.join(medida.fallos)}." if medida.fallos else "Cumple.",
    ]
    return "\n".join(lineas)


def main() -> int:
    opciones = argparse.ArgumentParser(description="Mide la sincronía de un vídeo exportado.")
    opciones.add_argument("video", type=Path)
    video = opciones.parse_args().video
    if not video.is_file():
        print(f"No existe {video}.", file=sys.stderr)
        return 1
    try:
        medida = verificar(video)
    except (NoSePuedeMedir, RuntimeError) as fallo:
        print(fallo, file=sys.stderr)
        return 1
    print(describir(medida))
    return 1 if medida.fallos else 0


if __name__ == "__main__":
    sys.exit(main())
