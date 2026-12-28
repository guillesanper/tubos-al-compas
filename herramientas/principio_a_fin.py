"""El vídeo de una canción propia, de principio a fin y solo con la interfaz.

Lo hacen las pruebas de la pantalla, con los diálogos simulados, y la comprobación del paquete,
con los de Windows. La canción se inventa: una melodía en Re mayor que no cabe en los tubos.
"""

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from exportacion import analizar_video, leer_fotograma, variedad_del_fondo
from gestos import escribir_tempo, esperar_piano_roll, pulsar_nota
from imagenes_de_prueba import crear_imagen
from pantalla import CONTROL, Pagina
from tubos.audio.sintesis import MUESTRAS_POR_SEGUNDO, TUBO, Sonido, escribir_wav, sintetizar
from tubos.musica.tempo import TICKS_POR_NEGRA, CambioTempo, MapaTempo
from verificar_sincronia import Medida, verificar

MELODIA = (62, 66, 69, 74, 73, 71, 67, 64)
"""Dos compases de negras en Re mayor. En la canción suenan `VECES` veces seguidas."""
VECES = 4
TEMPO = 96
SILENCIO = 1
"""Segundos sin música al final: el último compás se marca justo ahí."""
ANTICIPACION = 2
TEMPO_A_OIDO = "95"
COMPAS_1 = 0.51
"""Un compás dura 2,5 s: su principio cae en una centésima, y con las flechas se marca exacto."""
FONDO_MINIMO = 3
"""Niveles que varía el fondo con una imagen. Sin ella no llega a 1,3."""

Elegir = Callable[[str, Path], None]
"""Pulsa un botón que abre un diálogo y elige en él ese archivo."""


@dataclass(frozen=True)
class Video:
    medida: Medida
    segundos: float
    previstos: float
    """Lo que dura la canción más la anticipación."""
    variedad: float


def _crear_cancion(ruta: Path) -> None:
    negra = TICKS_POR_NEGRA
    alturas = MELODIA * VECES
    sonidos = [Sonido(i * negra, negra // 2, midi, TUBO) for i, midi in enumerate(alturas)]
    musica = sintetizar(sonidos, MapaTempo([CambioTempo(0, TEMPO)]), len(alturas) * negra)
    antes, despues = (np.zeros(round(s * MUESTRAS_POR_SEGUNDO)) for s in (COMPAS_1, SILENCIO))
    escribir_wav(ruta, np.concatenate([antes, musica, despues]).astype("<i2"))


def _comprobar_el_ritmo(pagina: Pagina) -> None:
    """Lo que se ha encontrado al abrir la canción tiene que valer sin tocar nada."""
    pagina.esperar_texto("Ritmo detectado")
    tempo = float(pagina.evaluar("document.querySelector('.tempo input').value").replace(",", "."))
    if abs(tempo - TEMPO) > 0.05:
        raise AssertionError(f"La canción va a {TEMPO} y se ha detectado {tempo}")


def _marcar_el_ritmo(pagina: Pagina) -> None:
    """Con un tempo aproximado y dos marcas, el principio del compás 1 y el final."""
    escribir_tempo(pagina, TEMPO_A_OIDO)
    pagina.esperar_texto("Tempo aproximado")
    pagina.evaluar("document.querySelector('.marco').focus()")
    pagina.teclear("Home")
    pagina.teclear("ArrowRight", round(COMPAS_1 * 100))
    pagina.pulsar("El compás 1 empieza aquí")
    pagina.evaluar("document.querySelector('.marco').focus()")
    pagina.teclear("End")
    pagina.teclear("ArrowLeft", SILENCIO * 100)
    pagina.pulsar("Aquí empieza otro compás")
    pagina.esperar_texto("Tempo ajustado")


def _volver_al_detectado(pagina: Pagina) -> None:
    pagina.pulsar("Volver al ritmo detectado")
    pagina.esperar_texto("Ritmo detectado")
    # El piano roll enseña lo que hay alrededor del cursor.
    pagina.evaluar("document.querySelector('.marco').focus()")
    pagina.teclear("Home")
    pagina.esperar("document.querySelector('[aria-label^=\"Trozo del piano\"]')?.value === '0'")


def _escribir_las_notas(pagina: Pagina) -> None:
    """La melodía con el ratón, y lo que se repite, duplicándolo con el teclado."""
    esperar_piano_roll(pagina)
    for i, midi in enumerate(MELODIA):
        pulsar_nota(pagina, COMPAS_1 + (i + 0.5) * 60 / TEMPO, midi)
        pagina.esperar_texto(f"{i + 1} nota")
    notas = len(MELODIA)
    while notas < len(MELODIA) * VECES:
        pagina.teclear("a", con=CONTROL)
        pagina.teclear("d", con=CONTROL)
        notas *= 2
        pagina.esperar_texto(f"{notas} notas.")


def crear_proyecto(pagina: Pagina, elegir: Elegir, carpeta: Path) -> Path:
    """De la canción al proyecto guardado, con sus notas, otro tono y una foto."""
    cancion = carpeta / "Mi canción en Re.wav"
    _crear_cancion(cancion)
    pagina.pulsar("Nuevo proyecto…")
    pagina.escribir("Nombre", "Canción de la clase de 3.º")
    elegir("Elegir canción…", cancion)
    pagina.pulsar("Crear proyecto")
    pagina.esperar("!document.querySelector('dialog[open]')", 60)
    _comprobar_el_ritmo(pagina)
    # A mano también se puede, pero el vídeo se hace con el que ha encontrado la aplicación.
    _marcar_el_ritmo(pagina)
    _volver_al_detectado(pagina)
    _escribir_las_notas(pagina)
    # El Fa♯ y el Do♯ no tienen tubo, y el Re agudo se sale.
    pagina.esperar_texto("sin tubo")
    pagina.pulsar("Cambiar al mejor tono")
    pagina.esperar("!document.body.innerText.includes('sin tubo')", 120)
    pagina.esperar("!document.querySelector('progress')", 120)
    foto = carpeta / "Foto de la clase.jpg"
    crear_imagen("clara").save(foto, quality=92)
    elegir("Elegir imagen…", foto)
    pagina.esperar_texto(foto.name)
    pagina.esperar("!document.querySelector('.imagen progress')")
    proyecto = carpeta / "Canción de la clase.tubos"
    elegir("Guardar…", proyecto)
    pagina.esperar_texto(f"{proyecto.name}: guardado", 60)
    # El proyecto se tiene que bastar solo.
    cancion.unlink()
    foto.unlink()
    return proyecto


def exportar_proyecto(pagina: Pagina, elegir: Elegir, proyecto: Path) -> Video:
    """Abre el proyecto otro día, exporta el vídeo y mide si va con la música."""
    elegir("Abrir proyecto…", proyecto)
    pagina.esperar_texto(f"{proyecto.name}: guardado", 120)
    pagina.esperar_texto(f"{len(MELODIA) * VECES} notas.")
    pagina.pulsar("1080p")
    pagina.pulsar("60")
    video = proyecto.with_suffix(".mp4")
    elegir("Exportar vídeo…", video)
    pagina.esperar_texto("Vídeo guardado", 300)
    return Video(
        medida=verificar(video),
        segundos=float(analizar_video(video)["duracion"]),
        previstos=ANTICIPACION + COMPAS_1 + len(MELODIA) * VECES * 60 / TEMPO + SILENCIO,
        variedad=variedad_del_fondo(leer_fotograma(video, 1)),
    )
