"""Exporta de verdad en un navegador y revisa el MP4 con FFprobe.

Necesita FFmpeg, npm y Chrome, Chromium o Edge con H.264.
"""

import shutil
import subprocess
import sys
from fractions import Fraction

import numpy as np
import pytest
from exportacion import (
    ANTICIPACION,
    analizar_video,
    compilar_pagina,
    exportar,
    leer_fotograma,
    medir_retraso,
    unir,
    variedad_del_fondo,
)
from imagenes_de_prueba import crear_imagen
from tubos.audio.demostracion import crear_audio, crear_escena
from tubos.contratos import Compas, EstadoTrabajo, Golpe, Pulso
from tubos.exportacion import codificacion
from tubos.rutas import buscar_programa
from verificar_sincronia import verificar

VIAS = ("webcodecs", "ffmpeg")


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


@pytest.mark.parametrize("via", VIAS)
@pytest.mark.parametrize(("alto", "fps"), [(720, 30), (720, 60), (1080, 30), (1080, 60)])
def test_el_video_tiene_los_fotogramas_exactos(pagina, escena_corta, tmp_path, alto, fps, via):
    resultado = exportar(pagina, escena_corta, alto, fps, tmp_path, sin_webcodecs=via == "ffmpeg")
    assert resultado.informe["fin"] == "terminado", resultado.informe
    # Sin WebCodecs pasa sola a FFmpeg.
    assert resultado.informe["vias"] == [via]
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


@pytest.mark.parametrize("via", VIAS)
@pytest.mark.parametrize(("fondo", "luz"), [("oscuro", (0, 60)), ("blanco", (245, 255))])
def test_el_video_lleva_el_fondo_elegido(pagina, escena_corta, tmp_path, fondo, luz, via):
    resultado = exportar(
        pagina, escena_corta, 720, 30, tmp_path, sin_webcodecs=via == "ffmpeg", fondo=fondo
    )
    assert resultado.informe["vias"] == [via]
    # La esquina de arriba a la izquierda, donde solo hay fondo.
    esquina = _planos(resultado.video, 1)[0].reshape(720, 1280)[:12, :200]
    assert luz[0] <= esquina.mean() <= luz[1]


@pytest.fixture(scope="module")
def con_imagen(pagina, audio, tmp_path_factory):
    """La demostración completa sobre una imagen, por cada vía."""
    finales = {}
    for via in VIAS:
        carpeta = tmp_path_factory.mktemp(f"imagen-{via}")
        resultado = exportar(
            pagina,
            crear_escena(),
            720,
            30,
            carpeta,
            sin_webcodecs=via == "ffmpeg",
            imagen=crear_imagen("oscura"),
        )
        assert resultado.informe["vias"] == [via], resultado.informe
        finales[via] = carpeta / "con-imagen.mp4"
        trabajo = unir(resultado.video, audio, finales[via], 1213 / 30)
        assert trabajo.estado == EstadoTrabajo.COMPLETADO, trabajo.error
    return finales


def test_con_imagen_las_dos_vias_dan_lo_mismo_y_sigue_la_sincronia(con_imagen, demostraciones):
    for via in VIAS:
        assert analizar_video(con_imagen[via])["tiempos"] == [Fraction(n, 30) for n in range(1213)]
        medida = verificar(con_imagen[via])
        assert medida.fallos == []
        assert medida.maximo < 0.001
    for segundo in (0, 9.5, 40):
        una, otra = (leer_fotograma(con_imagen[via], segundo).astype(int) for via in VIAS)
        lisa = leer_fotograma(demostraciones["ffmpeg"], segundo)
        diferencia = np.abs(una - otra).mean()
        print(f"Entre las dos vías, en {segundo} s: {diferencia:.2f} de 255")
        assert diferencia < 3
        # Es la imagen, con sus luces y sus sombras, y no el fondo liso.
        assert variedad_del_fondo(una) > 4 > 1.5 > variedad_del_fondo(lisa)


@pytest.fixture(scope="module")
def audio(tmp_path_factory):
    ruta = tmp_path_factory.mktemp("audio") / "demostracion.wav"
    crear_audio(ruta)
    return ruta


@pytest.fixture(scope="module")
def demostraciones(pagina, audio, tmp_path_factory):
    """La demostración completa, con audio, por cada vía."""
    finales = {}
    for via in VIAS:
        carpeta = tmp_path_factory.mktemp(via)
        resultado = exportar(
            pagina, crear_escena(), 720, 30, carpeta, sin_webcodecs=via == "ffmpeg"
        )
        assert resultado.informe["fin"] == "terminado", resultado.informe
        assert resultado.informe["vias"] == [via]
        assert resultado.informe["video"]["fotogramas"] == 1213
        finales[via] = carpeta / "demostracion.mp4"
        trabajo = unir(resultado.video, audio, finales[via], 1213 / 30)
        assert trabajo.estado == EstadoTrabajo.COMPLETADO, trabajo.error
    return finales


@pytest.mark.parametrize("via", VIAS)
def test_exporta_la_demostracion_completa_con_audio(demostraciones, audio, via):
    escena = crear_escena()
    esperados = int((escena.duracion + ANTICIPACION) * 30 + 1e-6) + 1
    final = analizar_video(demostraciones[via])
    assert final["errores"] == ""
    assert final["pistas"] == ["video", "audio"]
    assert final["fotogramas"] == esperados == 1213
    assert final["duracion"] == Fraction(esperados, 30)
    assert final["tiempos"] == [Fraction(n, 30) for n in range(esperados)]
    # El audio retrasado termina con la escena, dentro del último fotograma.
    assert 0 <= final["duracion"] - final["audio"]["duracion"] <= Fraction(1, 30)
    assert escena.golpes[0].t == 0
    retraso, primer_golpe = medir_retraso(demostraciones[via], audio)
    assert retraso == pytest.approx(ANTICIPACION, abs=0.001)
    assert primer_golpe == pytest.approx(ANTICIPACION, abs=0.01)
    # A 100 negras por minuto, todos los golpes caen justo en un fotograma: no hay redondeo.
    medida = verificar(demostraciones[via])
    assert medida.fallos == []
    assert medida.maximo < 0.001


def _planos(video, segundo):
    """Un fotograma decodificado, sin convertir sus colores: Y, U y V."""
    orden = [buscar_programa("ffmpeg"), "-v", "error", "-ss", str(segundo), "-i", video]
    salida = subprocess.run(
        [*orden, "-frames:v", "1", "-f", "rawvideo", "-"],
        check=True,
        capture_output=True,
        timeout=30,
    )
    valores = np.frombuffer(salida.stdout, np.uint8).astype(int)
    luz = 1280 * 720
    assert len(valores) == luz * 3 // 2
    return valores[:luz], valores[luz : luz * 5 // 4], valores[luz * 5 // 4 :]


def test_las_dos_vias_dan_la_misma_imagen(demostraciones):
    una, otra = (analizar_video(demostraciones[via]) for via in VIAS)
    assert una["color"] == otra["color"]
    for segundo in (0, 2, 9.5, 21, 40):
        planos = (_planos(demostraciones[via], segundo) for via in VIAS)
        for nombre, a, b in zip("YUV", *planos, strict=True):
            # Las dos comprimen con pérdida: la media es de más o menos un nivel de 255.
            assert np.abs(a - b).mean() < 2, f"{nombre} en {segundo} s"


@pytest.mark.parametrize("via", VIAS)
def test_cancelar_no_deja_restos(pagina, tmp_path, via):
    resultado = exportar(
        pagina,
        crear_escena(),
        1080,
        60,
        tmp_path,
        cancelar_en={"webcodecs": 600, "ffmpeg": 300}[via],
        sin_webcodecs=via == "ffmpeg",
    )
    assert resultado.informe["fin"] == "cancelado", resultado.informe
    assert resultado.informe["vias"] == [via]
    # Se ha cancelado con parte del vídeo ya en el disco.
    assert resultado.maximo_recibido > 0
    assert resultado.video is None
    assert resultado.restos == []


def test_si_falla_ffmpeg_lo_explica_y_no_deja_restos(pagina, escena_corta, tmp_path, monkeypatch):
    # Lee unos cuantos fotogramas, deja un archivo a medias y termina mal.
    codigo = (
        "import sys; open(sys.argv[1], 'wb').write(sys.stdin.buffer.read(20_000_000)); "
        "print('disco lleno'); sys.exit(1)"
    )
    monkeypatch.setattr(
        codificacion, "_orden", lambda *datos: [sys.executable, "-c", codigo, datos[-1]]
    )
    resultado = exportar(pagina, escena_corta, 720, 30, tmp_path, sin_webcodecs=True)
    assert resultado.informe["fin"] == "error", resultado.informe
    assert resultado.informe["error"]["codigo"] == "codificacion_fallida"
    assert "disco lleno" in resultado.informe["error"]["mensaje"]
    assert resultado.restos == []


# Lo que se añade al worker, y nada más que al worker: la página sigue creyendo que hay H.264.
_SIN_CODIFICADOR = "self.VideoEncoder = undefined;"
_FALLA_A_MEDIAS = """\
self.VideoEncoder = class extends self.VideoEncoder {
  veces = 0;
  encode(...datos) {
    if (++this.veces === 60) throw new DOMException("Fallo simulado", "EncodingError");
    super.encode(...datos);
  }
};
"""


@pytest.mark.parametrize("cambio", [_SIN_CODIFICADOR, _FALLA_A_MEDIAS], ids=["falta", "a_medias"])
def test_si_h264_falla_empieza_de_nuevo_con_ffmpeg(pagina, escena_corta, tmp_path, cambio):
    copia = tmp_path / "pagina"
    shutil.copytree(pagina, copia)
    [trabajador] = copia.glob("assets/trabajador-*.js")
    codigo = trabajador.read_text(encoding="utf-8")
    trabajador.write_text(cambio + codigo, encoding="utf-8")

    resultado = exportar(copia, escena_corta, 720, 30, tmp_path)
    assert resultado.informe["fin"] == "terminado", resultado.informe
    assert resultado.informe["vias"] == ["webcodecs", "ffmpeg"]
    # Del primer intento no queda nada, ni en el disco ni en el vídeo.
    assert resultado.restos == []
    assert analizar_video(resultado.video)["tiempos"] == [Fraction(n, 30) for n in range(91)]
