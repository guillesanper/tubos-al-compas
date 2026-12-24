"""Comprueba el verificador con vídeos cortos: uno bueno y otros estropeados a propósito.

La medida de 5 minutos no está aquí: es `herramientas/medida_larga.py`.
"""

import subprocess

import numpy as np
import pytest
from escena_larga import crear_cancion
from exportacion import ANTICIPACION, compilar_pagina, exportar, unir
from tubos.contratos import EstadoTrabajo
from tubos.rutas import buscar_programa
from verificar_sincronia import (
    SEPARACION,
    NoSePuedeMedir,
    buscar_destellos,
    buscar_sonidos,
    comparar,
    leer_sonido,
    leer_tubos,
    verificar,
)

VIAS = ("webcodecs", "ffmpeg")
FPS = 60


@pytest.fixture(scope="module")
def cancion():
    return crear_cancion(10)


@pytest.fixture(scope="module")
def videos(cancion, tmp_path_factory):
    """La misma canción corta, con audio, por cada vía."""
    pagina = compilar_pagina()
    escena = cancion.escena()
    finales = {}
    for via in VIAS:
        carpeta = tmp_path_factory.mktemp(via)
        resultado = exportar(pagina, escena, 720, FPS, carpeta, sin_webcodecs=via == "ffmpeg")
        assert resultado.informe["fin"] == "terminado", resultado.informe
        assert resultado.informe["vias"] == [via]
        audio = carpeta / "audio.wav"
        cancion.crear_audio(audio)
        finales[via] = carpeta / "final.mp4"
        trabajo = unir(resultado.video, audio, finales[via], escena.duracion + ANTICIPACION)
        assert trabajo.estado == EstadoTrabajo.COMPLETADO, trabajo.error
    return finales


def _estropear(video, destino, *cambio):
    """Copia el vídeo con los tiempos de su imagen cambiados. El audio queda igual."""
    orden = [buscar_programa("ffmpeg"), "-v", "error", "-nostdin", "-y", *cambio, "-i", video]
    subprocess.run(
        [*orden, "-i", video, "-map", "0:v", "-map", "1:a", "-c", "copy", destino],
        check=True,
        timeout=60,
    )
    return destino


@pytest.mark.parametrize("via", VIAS)
def test_encuentra_todos_los_golpes_en_la_imagen_y_en_el_sonido(videos, cancion, via):
    golpes = np.unique([golpe.t for golpe in cancion.escena().golpes]) + ANTICIPACION
    sonidos = buscar_sonidos(leer_sonido(videos[via]))
    assert len(sonidos) == len(golpes)
    assert np.abs(sonidos - golpes).max() < 0.0002
    destellos = buscar_destellos(*leer_tubos(videos[via]))
    assert len(destellos) == len(golpes)
    # Cada uno se ve en el primer fotograma que no es anterior al golpe.
    assert (destellos - golpes).min() > -1e-5
    assert (destellos - golpes).max() < 1 / FPS


@pytest.mark.parametrize("via", VIAS)
def test_las_dos_vias_cumplen(videos, cancion, via):
    medida = verificar(videos[via])
    assert medida.fallos == []
    assert medida.fotograma == pytest.approx(1 / FPS, abs=1e-6)
    assert len(medida.desfases) >= 10
    assert medida.instantes[0] == pytest.approx(ANTICIPACION, abs=0.001)
    # El último golpe es la última negra: se mide el vídeo entero.
    assert medida.instantes[-1] == pytest.approx(
        cancion.escena().golpes[-1].t + ANTICIPACION, abs=0.001
    )


@pytest.mark.parametrize("retraso", [-0.1, 0.1])
def test_detecta_un_retraso_conocido(videos, tmp_path, retraso):
    buena = verificar(videos["ffmpeg"])
    malo = _estropear(videos["ffmpeg"], tmp_path / "malo.mp4", "-itsoffset", str(retraso))
    medida = verificar(malo)
    assert "el desfase máximo pasa de un fotograma" in medida.fallos
    assert "hay deriva" not in medida.fallos
    for nombre in ("inicial", "final"):
        cambio = getattr(medida, nombre) - getattr(buena, nombre)
        # El archivo guarda los comienzos de las pistas en milisegundos.
        assert cambio == pytest.approx(retraso, abs=0.0015)


def test_detecta_una_deriva_conocida(videos, tmp_path):
    buena = verificar(videos["ffmpeg"])
    malo = _estropear(videos["ffmpeg"], tmp_path / "malo.mp4", "-itsscale", "1.005")
    medida = verificar(malo)
    assert "hay deriva" in medida.fallos
    duracion = medida.instantes[-1] - medida.instantes[0]
    assert medida.deriva - buena.deriva == pytest.approx(0.005 * duracion, abs=0.0015)


def test_un_destello_sin_sonido_no_cumple():
    tiempos = np.arange(600) / FPS
    destellos = np.array([1.0, 2.0, 3.0, 4.0])
    medida = comparar(tiempos, destellos, np.array([1.0, 2.0, 4.0]))
    assert medida.sin_sonido == [3.0]
    assert medida.fallos == ["destellos sin su sonido: 1 (primeros: 3.00 s)"]


def test_no_mide_golpes_demasiado_juntos():
    tiempos = np.arange(600) / FPS
    juntos = np.arange(1, 5, SEPARACION / 2)
    with pytest.raises(NoSePuedeMedir):
        comparar(tiempos, juntos, juntos)
    with pytest.raises(NoSePuedeMedir):
        comparar(tiempos, np.array([1.0, 2.0, 3.0]), np.array([]))
