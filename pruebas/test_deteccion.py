"""El tempo que se encuentra al abrir una canción."""

import threading

import numpy as np
import pytest
from canciones_con_ritmo import crear
from medir_deteccion import CAMBIOS, CUATRO, comparar
from tubos.audio import ataques
from tubos.audio.ataques import SEGUNDOS_MAXIMOS
from tubos.audio.deteccion import SEGUNDOS_MINIMOS, detectar_ritmo
from tubos.audio.sintesis import MUESTRAS_POR_SEGUNDO, escribir_wav
from tubos.contratos import Deteccion
from tubos.musica.compases import TipoCompas
from tubos.trabajos.contexto import ContextoTrabajo, TrabajoCancelado


@pytest.fixture
def detectar(tmp_path):
    contexto = ContextoTrabajo(tmp_path, threading.Event(), lambda *_: None)

    def detectar(onda, compas=CUATRO):
        ruta = tmp_path / "cancion.wav"
        escribir_wav(ruta, onda)
        return detectar_ritmo(contexto, ruta, compas)

    return detectar


@pytest.mark.parametrize(
    ("estilo", "tempo"),
    [
        ("pop", 97.3),
        ("pop", 128),
        ("electronica", 120),
        ("reggae", 88),
        ("infantil", 104.6),
        ("balada", 76),
        ("swing", 133.7),
        ("vals", 112),
    ],
)
def test_encuentra_el_tempo_y_el_compas_1(detectar, estilo, tempo):
    cancion = crear(estilo, tempo, 60, semilla=7)
    acierto = comparar(cancion, *detectar(cancion.onda, TipoCompas(cancion.por_compas, 4)))
    print(f"{estilo} a {tempo}: {acierto}")
    assert acierto.tempo == "exacto"
    assert acierto.compas_1
    # El último pulso, igual de bien que el primero.
    assert acierto.peor < 0.02


@pytest.mark.parametrize("cambio", ["acelera", "respira"])
@pytest.mark.parametrize("estilo", ["pop", "infantil"])
def test_si_el_tempo_cambia_no_propone_ninguno(detectar, estilo, cambio):
    ritmo, deteccion = detectar(crear(estilo, 108, 60, 7, CAMBIOS[cambio]).onda)
    assert ritmo is None
    assert deteccion is Deteccion.VARIABLE


def _segundos(cuantos):
    return round(cuantos * MUESTRAS_POR_SEGUNDO)


@pytest.mark.parametrize(
    "onda",
    [
        np.zeros(_segundos(20)),
        np.zeros(10),
        np.random.default_rng(1).normal(0, 5000, _segundos(30)),
        8000 * np.sin(np.arange(_segundos(30)) * 0.05),
        crear("pop", 120, 10).onda[: _segundos(SEGUNDOS_MINIMOS - 1)],
        crear("pop", 120, 10).onda[_segundos(3) : _segundos(4)],
        crear("pop", 120, 10).onda[_segundos(3) : _segundos(3.2)],
    ],
    ids=["silencio", "casi nada", "ruido", "una nota", "muy corta", "un segundo", "un golpe"],
)
def test_sin_un_pulso_claro_no_inventa_nada(detectar, onda):
    assert detectar(onda) == (None, Deteccion.SIN_PULSO)


def test_en_seis_por_ocho_el_pulso_es_la_negra_con_puntillo(detectar):
    cancion = crear("infantil", 100, 40, semilla=3)
    ritmo, _ = detectar(cancion.onda, TipoCompas(6, 8))
    assert (ritmo.numerador, ritmo.denominador) == (6, 8)
    assert ritmo.negras_por_minuto == pytest.approx(150, abs=0.05)
    pulso = np.argmin(np.abs(cancion.pulsos - ritmo.compas_1))
    assert cancion.pulsos[pulso] == pytest.approx(ritmo.compas_1, abs=0.02)
    # Dos pulsos por compás: puede empezar en el primero o en el tercero de los suyos.
    assert pulso % 2 == 0


def test_una_cancion_muy_baja_tambien_vale(detectar):
    cancion = crear("infantil", 100, 40, semilla=3)
    ritmo, _ = detectar(cancion.onda * 0.01)
    assert ritmo.negras_por_minuto == pytest.approx(100, abs=0.05)


def test_el_compas_1_espera_a_que_empiece_la_musica(detectar):
    cancion = crear("pop", 120, 40, semilla=3)
    ritmo, _ = detectar(np.concatenate([np.zeros(_segundos(5)), cancion.onda]))
    assert ritmo.compas_1 == pytest.approx(5 + cancion.pulsos[0], abs=0.02)


def test_de_una_cancion_enorme_solo_mira_el_principio(detectar, monkeypatch):
    assert SEGUNDOS_MAXIMOS >= 600
    monkeypatch.setattr(ataques, "SEGUNDOS_MAXIMOS", 30)
    cancion = crear("pop", 120, 60, semilla=3)
    onda = cancion.onda.copy()
    onda[_segundos(30) :] = 0
    ritmo, _ = detectar(onda)
    assert ritmo.negras_por_minuto == pytest.approx(120, abs=0.05)


def test_se_puede_cancelar(tmp_path):
    cancelado = threading.Event()
    cancelado.set()
    contexto = ContextoTrabajo(tmp_path, cancelado, lambda *_: None)
    ruta = crear("pop", 120, 10).guardar(tmp_path / "cancion.wav")
    with pytest.raises(TrabajoCancelado):
        detectar_ritmo(contexto, ruta, CUATRO)
