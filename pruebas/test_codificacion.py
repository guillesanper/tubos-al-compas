"""Plan B: envía fotogramas a FFmpeg por el servidor, como hace la interfaz."""

import http.client
import subprocess
import sys
import threading
import time
from fractions import Fraction
from urllib.parse import urlsplit

import numpy as np
import pytest
from exportacion import analizar_video
from tubos.exportacion import codificacion
from tubos.rutas import buscar_programa
from tubos.trabajos import procesos

ANCHO, ALTO, FPS, TOTAL = 320, 180, 30, 45
TAMANO = ANCHO * ALTO * 3 // 2
LIMITE = 20


def _fotograma(n, tamano=TAMANO):
    """Gris liso, distinto en cada fotograma."""
    luz = tamano * 2 // 3
    return bytes([40 + 4 * n]) * luz + bytes([128]) * (tamano - luz)


def _enviar(direccion, n, datos=None, posicion=None, metodo="PUT", **cabeceras):
    datos = _fotograma(n) if datos is None else datos
    posicion = n * len(datos) if posicion is None else posicion
    partes = urlsplit(direccion)
    conexion = http.client.HTTPConnection("127.0.0.1", partes.port, timeout=LIMITE)
    try:
        rango = f"bytes {posicion}-{posicion + len(datos) - 1}/*"
        conexion.request(metodo, partes.path, datos, {"Content-Range": rango, **cabeceras})
        return conexion.getresponse().status
    finally:
        conexion.close()


def _iniciar(puente, ancho=ANCHO, alto=ALTO, total=TOTAL):
    datos = puente.codificar_video(ancho, alto, FPS, total)["datos"]
    return datos["job_id"], datos["direccion"]


def _terminar(puente, job_id):
    fin = time.monotonic() + LIMITE
    while (trabajo := puente.consultar_trabajo(job_id)["datos"])["estado"] in (
        "pendiente",
        "en_curso",
    ):
        assert time.monotonic() < fin, "El trabajo no ha terminado a tiempo"
        time.sleep(0.02)
    return trabajo


@pytest.fixture
def programas(monkeypatch):
    """Los programas que se abren, para saber si siguen en marcha."""
    abiertos = []

    class Popen(subprocess.Popen):
        def __init__(self, orden, **opciones):
            super().__init__(orden, **opciones)
            if "stdin" in opciones:
                abiertos.append(self)

    monkeypatch.setattr(procesos.subprocess, "Popen", Popen)
    return abiertos


@pytest.fixture
def sin_restos(tmp_path, programas):
    def comprobar():
        assert [r for r in (tmp_path / "temporales").rglob("*") if r.is_file()] == []
        assert programas
        assert all(programa.poll() is not None for programa in programas)

    return comprobar


def _sustituir_ffmpeg(monkeypatch, codigo):
    orden = [sys.executable, "-c", f"import sys, time; entrada = sys.stdin.buffer; {codigo}"]
    monkeypatch.setattr(codificacion, "_orden", lambda *_: orden)


def test_crea_un_video_con_los_fotogramas_tiempos_y_colores_exactos(puente, sin_restos):
    job_id, direccion = _iniciar(puente)
    assert [_enviar(direccion, n) for n in range(TOTAL)] == [204] * TOTAL
    trabajo = _terminar(puente, job_id)
    assert trabajo["error"] is None
    recibido = trabajo["resultado"]
    # Queda en una recepción normal: se puede unir o descartar como cualquier otra.
    video = puente._medios.completar_recepcion(recibido["id"], recibido["tamano"])
    analisis = analizar_video(video)
    assert analisis["errores"] == ""
    assert analisis["codec"] == "h264"
    assert (analisis["ancho"], analisis["alto"]) == (ANCHO, ALTO)
    assert analisis["duracion"] == Fraction(TOTAL, FPS)
    assert analisis["tiempos"] == [Fraction(n, FPS) for n in range(TOTAL)]
    assert analisis["color"][1:] == ["pc", "bt709", "iec61966-2-1", "bt709"]

    orden = [buscar_programa("ffmpeg"), "-v", "error", "-i", video, "-f", "rawvideo", "-"]
    crudo = subprocess.run(orden, check=True, capture_output=True, timeout=LIMITE).stdout
    luces = np.frombuffer(crudo, np.uint8).reshape(TOTAL, -1)[:, : ANCHO * ALTO].mean(axis=1)
    assert luces == pytest.approx([40 + 4 * n for n in range(TOTAL)], abs=1)
    video.unlink()
    sin_restos()
    assert _enviar(direccion, 0) == 404


def test_descartar_el_video_terminado_lo_borra(puente, sin_restos):
    job_id, direccion = _iniciar(puente, total=1)
    assert _enviar(direccion, 0) == 204
    recibido = _terminar(puente, job_id)["resultado"]
    assert _enviar(recibido["direccion"], 0, b"", metodo="DELETE") == 204
    sin_restos()


def test_solo_admite_fotogramas_enteros_en_orden_y_con_la_clave(puente):
    job_id, direccion = _iniciar(puente, total=2)
    clave = urlsplit(direccion).path.split("/")[1]
    assert _enviar(direccion.replace(clave, "falsa"), 0) == 403
    assert _enviar(direccion, 0, Host="ejemplo.com") == 403
    assert _enviar(direccion, 1) == 409
    assert _enviar(direccion, 0, b"corto") == 409
    assert _enviar(direccion, 0, metodo="GET") == 404
    assert _enviar(direccion, 0, metodo="DELETE") == 404
    assert _enviar(direccion, 0) == 204
    assert _enviar(direccion, 0) == 409
    assert _enviar(direccion, 1) == 204
    # Nada de lo rechazado ha llegado a FFmpeg.
    assert _terminar(puente, job_id)["error"] is None


@pytest.mark.parametrize("medidas", [(0, 180, 30, 1), (321, 180, 30, 1), (320, 180, 30, 0)])
def test_rechaza_medidas_imposibles(puente, medidas):
    assert not puente.codificar_video(*medidas)["ok"]


@pytest.mark.parametrize("enviados", [0, 10])
@pytest.mark.parametrize("parar", ["cancelar", "cerrar"])
def test_parar_a_medias_termina_ffmpeg_y_no_deja_restos(
    puente, programas, sin_restos, enviados, parar
):
    job_id, direccion = _iniciar(puente)
    for n in range(enviados):
        assert _enviar(direccion, n) == 204
    fin = time.monotonic() + LIMITE
    while not programas:
        assert time.monotonic() < fin
        time.sleep(0.01)
    if parar == "cancelar":
        puente.cancelar_trabajo(job_id)
    else:
        puente._medios.descartar_recepciones()
        puente._trabajos.cerrar()
    assert _terminar(puente, job_id)["estado"] == "cancelado"
    sin_restos()
    assert _enviar(direccion, enviados) == 404


def test_si_ffmpeg_va_lento_el_envio_espera_y_se_puede_cancelar(puente, monkeypatch, sin_restos):
    _sustituir_ffmpeg(monkeypatch, "time.sleep(60)")
    job_id, direccion = _iniciar(puente, 1280, 720)
    # Más grande que lo que el sistema guarda por su cuenta entre dos programas.
    grande = _fotograma(0, 1280 * 720 * 3 // 2)
    estados = []
    hilo = threading.Thread(target=lambda: estados.append(_enviar(direccion, 0, grande)))
    hilo.start()
    hilo.join(1)
    assert estados == []
    puente.cancelar_trabajo(job_id)
    hilo.join(LIMITE)
    assert estados == [404]
    assert _terminar(puente, job_id)["estado"] == "cancelado"
    sin_restos()


def test_si_ffmpeg_falla_a_medias_cuenta_el_motivo(puente, monkeypatch, sin_restos):
    _sustituir_ffmpeg(
        monkeypatch, f"entrada.read({TAMANO * 3}); print('disco lleno'); print('frame=3'); exit(1)"
    )
    job_id, direccion = _iniciar(puente)
    estados = []
    while not estados or estados[-1] == 204:
        assert len(estados) < TOTAL
        estados.append(_enviar(direccion, len(estados)))
    assert estados[-1] == 404
    # La interfaz cancela en cuanto falla el envío. No debe tapar el motivo.
    puente.cancelar_trabajo(job_id)
    trabajo = _terminar(puente, job_id)
    assert trabajo["error"]["codigo"] == "codificacion_fallida"
    assert "disco lleno" in trabajo["error"]["mensaje"]
    sin_restos()


def test_si_ffmpeg_pierde_fotogramas_es_un_error(puente, monkeypatch, sin_restos):
    _sustituir_ffmpeg(monkeypatch, "entrada.read(); print('frame=1')")
    job_id, direccion = _iniciar(puente, total=2)
    assert [_enviar(direccion, n) for n in range(2)] == [204, 204]
    assert "1 fotogramas de 2" in _terminar(puente, job_id)["error"]["mensaje"]
    sin_restos()
