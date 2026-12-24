"""Une vídeos pequeños con FFmpeg y comprueba lo que queda en la carpeta elegida."""

import subprocess
import time
from fractions import Fraction

import pytest
from exportacion import ANTICIPACION, analizar_video, medir_retraso, unir
from tubos.audio.sintesis import TUBO, Sonido, escribir_wav, sintetizar
from tubos.contratos import EstadoTrabajo
from tubos.errores import ErrorTubos
from tubos.exportacion import union
from tubos.exportacion.destinos import Destinos, proponer_nombre
from tubos.exportacion.union import unir_video
from tubos.musica.tempo import CambioTempo, MapaTempo
from tubos.rutas import buscar_programa
from tubos.trabajos import GestorTrabajos

FOTOGRAMAS = 91


@pytest.fixture(scope="module")
def video(tmp_path_factory):
    ruta = tmp_path_factory.mktemp("video") / "video.mp4"
    orden = [buscar_programa("ffmpeg"), "-v", "error", "-f", "lavfi", "-i", "testsrc=r=30"]
    subprocess.run([*orden, "-frames:v", str(FOTOGRAMAS), "-c:v", "libx264", ruta], check=True)
    return ruta


@pytest.fixture(scope="module")
def audio(tmp_path_factory):
    """Un segundo: con el retraso, dura menos que el vídeo."""
    ruta = tmp_path_factory.mktemp("audio") / "audio.wav"
    tempo = MapaTempo([CambioTempo(0, 120)])
    escribir_wav(ruta, sintetizar([Sonido(0, 480, 60, TUBO)], tempo, 960))
    return ruta


@pytest.fixture
def carpeta(tmp_path):
    carpeta = tmp_path / "Mis vídeos"
    carpeta.mkdir()
    return carpeta


def _unir(video, audio, destino):
    return unir(video, audio, destino, FOTOGRAMAS / 30)


def test_conserva_los_fotogramas_y_retrasa_el_audio(video, audio, carpeta):
    destino = carpeta / "Canción nº 1.mp4"
    trabajo = _unir(video, audio, destino)
    assert trabajo.estado == EstadoTrabajo.COMPLETADO, trabajo.error
    assert trabajo.resultado == {"ruta": str(destino), "tamano": destino.stat().st_size}
    assert list(carpeta.iterdir()) == [destino]

    final = analizar_video(destino)
    assert final["errores"] == ""
    assert final["pistas"] == ["video", "audio"]
    assert final["fotogramas"] == FOTOGRAMAS
    assert final["tiempos"] == analizar_video(video)["tiempos"]
    assert final["duracion"] == Fraction(FOTOGRAMAS, 30)
    assert final["audio"]["codec"] == "aac"
    assert final["audio"]["inicio"] == 0
    retraso, primer_golpe = medir_retraso(destino, audio)
    assert retraso == pytest.approx(ANTICIPACION, abs=0.001)
    assert primer_golpe == pytest.approx(ANTICIPACION, abs=0.01)
    # El índice va delante para que se pueda reproducir sin leer el archivo entero.
    contenido = destino.read_bytes()
    assert contenido.index(b"moov") < contenido.index(b"mdat")


def test_sustituye_el_archivo_anterior_solo_si_termina(video, audio, carpeta, tmp_path):
    destino = carpeta / "video.mp4"
    destino.write_bytes(b"anterior")
    danado = tmp_path / "danado.mp4"
    danado.write_bytes(video.read_bytes()[:2000])

    trabajo = _unir(danado, audio, destino)
    assert trabajo.error.codigo == "union_fallida"
    assert "progress" not in trabajo.error.mensaje
    assert trabajo.error.solucion
    assert list(carpeta.iterdir()) == [destino]
    assert destino.read_bytes() == b"anterior"

    assert _unir(video, audio, destino).estado == EstadoTrabajo.COMPLETADO
    assert list(carpeta.iterdir()) == [destino]
    assert analizar_video(destino)["fotogramas"] == FOTOGRAMAS


def test_si_no_se_puede_poner_el_nombre_final_no_deja_restos(video, audio, carpeta):
    destino = carpeta / "video.mp4"
    destino.mkdir()
    assert _unir(video, audio, destino).error.codigo == "video_en_uso"
    assert list(carpeta.iterdir()) == [destino]


@pytest.mark.parametrize("parar", ["cancelar", "cerrar"])
def test_cancelar_o_cerrar_a_medias_no_deja_restos(
    video, audio, carpeta, tmp_path, monkeypatch, parar
):
    destino = carpeta / "video.mp4"
    destino.write_bytes(b"anterior")
    orden = union._orden

    def orden_lenta(*argumentos):
        """FFmpeg lee a velocidad real: tarda segundos en vez de milisegundos."""
        programa, *resto = orden(*argumentos)
        primera = resto.index("-i")
        return [programa, *resto[:primera], "-re", *resto[primera:]]

    monkeypatch.setattr(union, "_orden", orden_lenta)
    gestor = GestorTrabajos(tmp_path / "trabajos")
    job_id = gestor.iniciar(
        "union",
        lambda contexto: unir_video(
            contexto, video, audio, anticipacion=ANTICIPACION, duracion=3, destino=destino
        ),
    )
    fin = time.monotonic() + 15
    while len(list(carpeta.iterdir())) < 2:
        assert time.monotonic() < fin
        time.sleep(0.01)
    # Mientras tanto, nada tiene el nombre de un vídeo terminado.
    assert list(carpeta.glob("*.mp4")) == [destino]
    if parar == "cancelar":
        gestor.cancelar(job_id)
    gestor.cerrar()
    assert gestor.consultar(job_id).estado == EstadoTrabajo.CANCELADO
    assert list(carpeta.iterdir()) == [destino]
    assert destino.read_bytes() == b"anterior"


def _destinos(*respuestas):
    pendientes = list(respuestas)
    return Destinos(lambda carpeta, nombre: pendientes.pop(0))


@pytest.mark.parametrize(
    ("titulo", "nombre"),
    [
        ("Himno de la alegría", "Himno de la alegría.mp4"),
        ('¿Qué? AC/DC: "Uno"...', "¿Qué  AC DC   Uno.mp4"),
        ("../..", "Vídeo.mp4"),
        ("", "Vídeo.mp4"),
    ],
)
def test_propone_un_nombre_que_admite_windows(titulo, nombre):
    propuesto = proponer_nombre(titulo)
    assert " ".join(propuesto.split()) == " ".join(nombre.split())


def test_cada_eleccion_vale_una_vez(carpeta):
    destinos = _destinos(carpeta / "uno", None)
    elegido = destinos.elegir("Uno")
    assert elegido.ruta == str(carpeta / "uno.mp4")
    assert destinos.retirar(elegido.id) == carpeta / "uno.mp4"
    with pytest.raises(ErrorTubos):
        destinos.retirar(elegido.id)
    assert destinos.elegir("Dos") is None
    assert list(carpeta.iterdir()) == []


def test_avisa_antes_de_exportar_si_no_podra_guardar(carpeta):
    (carpeta / "uno.mp4").write_bytes(b"anterior")
    # El diálogo ha preguntado por «uno», no por «uno.mp4».
    with pytest.raises(ErrorTubos, match="Ya hay un vídeo"):
        _destinos(carpeta / "uno").elegir("Uno")
    with pytest.raises(ErrorTubos, match="esa carpeta"):
        _destinos(carpeta / "no existe" / "uno.mp4").elegir("Uno")
    assert _destinos(carpeta / "uno.mp4").elegir("Uno") is not None
    assert (carpeta / "uno.mp4").read_bytes() == b"anterior"
