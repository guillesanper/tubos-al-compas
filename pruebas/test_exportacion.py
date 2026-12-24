"""Exporta de verdad en un navegador y revisa el MP4 con FFprobe.

Necesita FFmpeg, npm y Chrome, Chromium o Edge con H.264.
"""

import shutil
from fractions import Fraction

import pytest
from exportacion import (
    ANTICIPACION,
    analizar_video,
    compilar_pagina,
    exportar,
    medir_retraso,
    unir,
)
from tubos.audio.demostracion import crear_audio, crear_escena
from tubos.contratos import Compas, EstadoTrabajo, Golpe, Pulso


@pytest.fixture(scope="module")
def pagina():
    return compilar_pagina()


@pytest.fixture(scope="module")
def escena_corta():
    completa = crear_escena()
    # No es un número entero de fotogramas: el último es el anterior al final.
    return completa.model_copy(
        update={
            "duracion": 1.01,
            "golpes": [Golpe(t=0, midi=60), Golpe(t=0.5, midi=64)],
            "pulsos": [Pulso(t=0, numero=1), Pulso(t=0.5, numero=2)],
            "compases": [Compas(t=0, numero=1)],
        }
    )


@pytest.mark.parametrize(("alto", "fps"), [(720, 30), (720, 60), (1080, 30), (1080, 60)])
def test_el_video_tiene_los_fotogramas_exactos(pagina, escena_corta, tmp_path, alto, fps):
    resultado = exportar(pagina, escena_corta, alto, fps, tmp_path)
    assert resultado.informe["fin"] == "terminado", resultado.informe
    assert resultado.restos == []

    # De -2 s a 1,01 s: 3,01 s, más el fotograma inicial.
    esperados = {30: 91, 60: 181}[fps]
    assert ANTICIPACION == 2
    assert resultado.informe["video"]["fotogramas"] == esperados
    video = analizar_video(resultado.video)
    assert video["errores"] == ""
    assert video["codec"] == "h264"
    assert (video["ancho"], video["alto"]) == ({720: 1280, 1080: 1920}[alto], alto)
    assert video["fotogramas"] == esperados
    assert video["fps"] == fps
    assert video["duracion"] == Fraction(esperados, fps)
    assert video["tiempos"] == [Fraction(n, fps) for n in range(esperados)]


def test_exporta_la_demostracion_completa_con_audio(pagina, tmp_path):
    escena = crear_escena()
    resultado = exportar(pagina, escena, 720, 30, tmp_path)
    assert resultado.informe["fin"] == "terminado", resultado.informe
    esperados = int((escena.duracion + ANTICIPACION) * 30 + 1e-6) + 1
    audio = tmp_path / "demostracion.wav"
    crear_audio(audio)
    destino = tmp_path / "demostracion.mp4"
    trabajo = unir(resultado.video, audio, destino, esperados / 30)
    assert trabajo.estado == EstadoTrabajo.COMPLETADO, trabajo.error

    final = analizar_video(destino)
    assert final["errores"] == ""
    assert final["pistas"] == ["video", "audio"]
    assert resultado.informe["video"]["fotogramas"] == final["fotogramas"] == esperados == 1213
    assert final["tiempos"] == [Fraction(n, 30) for n in range(esperados)]
    # El audio retrasado termina con la escena, dentro del último fotograma.
    assert 0 <= final["duracion"] - final["audio"]["duracion"] <= Fraction(1, 30)
    assert escena.golpes[0].t == 0
    retraso, primer_golpe = medir_retraso(destino, audio)
    assert retraso == pytest.approx(ANTICIPACION, abs=0.001)
    assert primer_golpe == pytest.approx(ANTICIPACION, abs=0.01)


def test_cancelar_no_deja_restos(pagina, tmp_path):
    resultado = exportar(pagina, crear_escena(), 1080, 60, tmp_path, cancelar_en=600)
    assert resultado.informe["fin"] == "cancelado", resultado.informe
    # Se ha cancelado con parte del vídeo ya en el disco.
    assert resultado.maximo_recibido > 0
    assert resultado.video is None
    assert resultado.restos == []


def test_sin_webcodecs_lo_explica_y_no_deja_restos(pagina, escena_corta, tmp_path):
    copia = tmp_path / "pagina"
    shutil.copytree(pagina, copia)
    [trabajador] = copia.glob("assets/trabajador-*.js")
    codigo = trabajador.read_text(encoding="utf-8")
    trabajador.write_text(f"self.VideoEncoder = undefined;{codigo}", encoding="utf-8")

    resultado = exportar(copia, escena_corta, 720, 30, tmp_path)
    assert resultado.informe["fin"] == "error", resultado.informe
    assert resultado.informe["error"]["codigo"] == "h264_no_disponible"
    assert resultado.restos == []
