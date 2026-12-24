"""El audio de la demostración, analizado sin mirar las notas de partida."""

import hashlib
import wave

import numpy as np
import pytest
from tubos.audio.demostracion import SEMITONOS_DEL_AUDIO, crear_audio, crear_escena
from tubos.audio.sintesis import MUESTRAS_POR_SEGUNDO, TUBO, Sonido, sintetizar
from tubos.musica.tempo import CambioTempo, MapaTempo

# Menos de un tercio de un fotograma a 60 imágenes por segundo.
TOLERANCIA = 0.005
VENTANA = MUESTRAS_POR_SEGUNDO // 1000


@pytest.fixture(scope="module")
def ruta(tmp_path_factory):
    ruta = tmp_path_factory.mktemp("demostracion") / "demostracion.wav"
    crear_audio(ruta)
    return ruta


@pytest.fixture(scope="module")
def audio(ruta):
    with wave.open(str(ruta), "rb") as archivo:
        assert archivo.getframerate() == MUESTRAS_POR_SEGUNDO
        assert (archivo.getnchannels(), archivo.getsampwidth()) == (1, 2)
        return np.frombuffer(archivo.readframes(archivo.getnframes()), "<i2") / 32768


def detectar_ataques(audio):
    """Segundos en que la energía aguda sube de golpe.

    Compara cada milisegundo con los 20 anteriores. Derivar dos veces realza los
    agudos del impacto frente a las notas que siguen sonando.
    """
    agudos = np.diff(np.concatenate([np.zeros(21 * VENTANA + 2), audio]), 2) ** 2
    suma = np.concatenate([[0], np.cumsum(agudos)])
    i = np.arange(20 * VENTANA, len(agudos) - VENTANA)
    ahora = (suma[i + VENTANA] - suma[i]) / VENTANA
    antes = (suma[i] - suma[i - 20 * VENTANA]) / (20 * VENTANA)
    sube = ahora > np.maximum(10 * antes, 0.05 * ahora.max())
    # Cada subida cuenta una vez; durante 50 ms se considera el mismo golpe.
    ataques = []
    for posicion in i[sube]:
        if not ataques or posicion - ataques[-1] > 50 * VENTANA:
            ataques.append(posicion)
    # Se detecta cuando el golpe entra por el final de la ventana.
    return (np.array(ataques) + VENTANA - 21 * VENTANA) / MUESTRAS_POR_SEGUNDO


def nota_que_suena(audio, ataque):
    """Nota MIDI más fuerte entre Do4 y Do♯5 justo después del ataque."""
    inicio = round((ataque + 0.02) * MUESTRAS_POR_SEGUNDO)
    trozo = audio[inicio : inicio + MUESTRAS_POR_SEGUNDO // 5]
    espectro = np.abs(np.fft.rfft(trozo * np.hanning(len(trozo)), 2**17))
    frecuencias = np.fft.rfftfreq(2**17, 1 / MUESTRAS_POR_SEGUNDO)
    zona = (frecuencias > 254) & (frecuencias < 570)
    return round(69 + 12 * np.log2(frecuencias[zona][espectro[zona].argmax()] / 440))


def test_los_ataques_coinciden_con_los_golpes(audio):
    golpes = np.array([golpe.t for golpe in crear_escena().golpes])
    ataques = detectar_ataques(audio)
    assert len(ataques) == len(golpes)
    errores = np.abs(ataques - golpes)
    print(f"{len(golpes)} golpes, error máximo {errores.max() * 1000:.3f} ms")
    assert errores.max() < TOLERANCIA


def test_cada_golpe_suena_un_tono_por_encima(audio):
    ataques = detectar_ataques(audio)
    sonido = [nota_que_suena(audio, ataque) for ataque in ataques]
    assert sonido == [golpe.midi + SEMITONOS_DEL_AUDIO for golpe in crear_escena().golpes]


def test_el_detector_nota_un_retraso(audio):
    retraso = np.zeros(MUESTRAS_POR_SEGUNDO // 50)
    movidos = detectar_ataques(np.concatenate([retraso, audio]))
    assert movidos - detectar_ataques(audio) == pytest.approx(0.02, abs=1e-4)


def test_el_audio_sigue_los_cambios_de_tempo():
    tempo = MapaTempo([CambioTempo(0, 60), CambioTempo(960, 120)])
    sonidos = [Sonido(tick, 480, 62, TUBO) for tick in range(0, 1920, 480)]
    audio = sintetizar(sonidos, tempo, 1920) / 32768
    assert len(audio) == 3 * MUESTRAS_POR_SEGUNDO
    assert detectar_ataques(audio) == pytest.approx([0, 1, 2, 2.5], abs=TOLERANCIA)


def test_el_audio_dura_lo_mismo_que_la_escena(audio):
    escena = crear_escena()
    assert len(audio) / MUESTRAS_POR_SEGUNDO == pytest.approx(escena.duracion, abs=1e-4)
    assert len(escena.compases) == 16
    assert 0.5 < np.abs(audio).max() < 1
    assert np.abs(audio[-10:]).max() < 0.001


def test_el_audio_es_siempre_el_mismo(ruta):
    """Si se cambia la canción o el sonido a propósito, hay que actualizar la huella."""
    huella = hashlib.sha256(ruta.read_bytes()).hexdigest()
    assert huella == "894a4360469fdbc27f0eaaa54a595408b15082586848f22901f37c87be09e1de"
