"""Archivos MIDI: lo exportado vuelve igual, y lo que venga de fuera se entiende o se explica."""

import random
import struct
import threading
import time
from pathlib import Path

import pytest
from mido import Message, MetaMessage, MidiFile, MidiTrack
from tubos.contratos import Nota, Partitura, Ritmo
from tubos.errores import ErrorTubos
from tubos.midi import LecturasMidi, guardar_midi, lecturas
from tubos.midi.lectura import TAMANO_MAXIMO
from tubos.trabajos.contexto import ContextoTrabajo, TrabajoCancelado


@pytest.fixture
def contexto(tmp_path):
    return ContextoTrabajo(tmp_path, threading.Event(), lambda *_: None)


def _partitura(notas, tempo=120, numerador=4, denominador=4):
    ritmo = Ritmo(
        negras_por_minuto=tempo,
        numerador=numerador,
        denominador=denominador,
        compas_1=5,
        margen=0.01,
    )
    return Partitura(ritmo=ritmo, notas=[Nota(tick=t, duracion=d, midi=m) for t, d, m in notas])


def _importar(contexto, ruta, pista=0):
    lecturas_midi = LecturasMidi()
    leido = lecturas_midi.leer(contexto, ruta)
    return leido, lecturas_midi.leer_pista(leido.id, pista)


def _como_tuplas(notas, semitonos=0):
    return [(nota.tick, nota.duracion, nota.midi - semitonos) for nota in notas]


MELODIA = [(0, 480, 60), (480, 240, 62), (480, 960, 67), (740, 13, 64), (99_999, 1, 72)]
ANACRUSA = [(-2881, 480, 65), (-480, 480, 67), (-1, 2, 60)]
PISADAS = [(0, 960, 60), (240, 240, 60), (300, 100, 60), (960, 480, 60), (1440, 480, 60)]


@pytest.mark.parametrize(
    "notas", [MELODIA, ANACRUSA + MELODIA, PISADAS], ids=["normal", "anacrusa", "pisadas"]
)
@pytest.mark.parametrize("semitonos", [0, 5, -12])
@pytest.mark.parametrize(
    ("tempo", "numerador", "denominador"),
    [(120, 4, 4), (97.3, 3, 4), (133.337, 6, 8), (20.001, 2, 4), (450, 6, 8)],
)
def test_exportar_e_importar_devuelve_las_mismas_notas(
    contexto, tmp_path, notas, semitonos, tempo, numerador, denominador
):
    ruta = tmp_path / "melodía.mid"
    partitura = _partitura(notas, tempo, numerador, denominador)
    guardado = guardar_midi(ruta, "Canción ñ 日本", partitura, semitonos)
    assert (guardado.notas, guardado.fuera) == (len(notas), 0)
    leido, pista = _importar(contexto, ruta)
    # Las alturas del archivo son las que suenan.
    assert _como_tuplas(pista.notas, semitonos) == sorted(notas)
    assert (pista.percusion, pista.repetidas, pista.sin_final, pista.ajustadas) == (0, 0, 0, 0)
    assert (leido.tempos, leido.compases) == (1, [f"{numerador}/{denominador}"])


def test_doscientas_melodias_al_azar_vuelven_iguales(contexto, tmp_path):
    azar = random.Random(8)
    ruta = tmp_path / "azar.mid"
    for _ in range(200):
        sitios = {(azar.randrange(-4000, 9000), azar.randrange(55, 65)) for _ in range(40)}
        notas = sorted((t, azar.randrange(1, 1500), m) for t, m in sitios)
        numerador, denominador = azar.choice([(2, 4), (3, 4), (4, 4), (6, 8), (7, 16)])
        partitura = _partitura(notas, azar.uniform(20, 450), numerador, denominador)
        assert guardar_midi(ruta, "Azar", partitura, 0).fuera == 0
        assert _como_tuplas(_importar(contexto, ruta)[1].notas) == notas


def test_la_anacrusa_se_escribe_en_su_pulso_para_otros_programas(tmp_path):
    ruta = tmp_path / "anacrusa.mid"
    guardado = guardar_midi(ruta, "Título", _partitura(ANACRUSA, 97.3, 3, 4), 2)
    assert guardado.compases_previos == 3
    midi = MidiFile(ruta)
    assert (midi.type, midi.ticks_per_beat, len(midi.tracks)) == (1, 480, 2)
    direccion, notas = midi.tracks
    tiempo = 0
    for mensaje in direccion:
        tiempo += mensaje.time
        if mensaje.type == "marker":
            assert tiempo == 3 * 1440
    tempo = next(m.tempo for m in direccion if m.type == "set_tempo")
    # En cuatro minutos, menos de un milisegundo.
    assert abs(240 * (60e6 / tempo / 97.3 - 1)) < 0.001
    primera = next(m for m in notas if m.type == "note_on")
    assert (primera.time, primera.note, primera.channel) == (3 * 1440 - 2881, 67, 0)


def test_en_seis_por_ocho_el_pulso_es_la_negra_con_puntillo(tmp_path):
    guardar_midi(tmp_path / "x.mid", "", _partitura(MELODIA, 90, 6, 8), 0)
    compas = next(m for m in MidiFile(tmp_path / "x.mid").tracks[0] if m.type == "time_signature")
    assert (compas.numerator, compas.denominator, compas.clocks_per_click) == (6, 8, 36)


def test_lo_que_no_cabe_se_cuenta(contexto, tmp_path):
    ruta = tmp_path / "x.mid"
    # Más agudas que la última de MIDI, y dieciséis de la misma altura a la vez.
    notas = [(0, 480, 120), (0, 480, 60), *((i, 1000, 62) for i in range(16))]
    guardado = guardar_midi(ruta, "", _partitura(notas), 12)
    assert (guardado.notas, guardado.fuera) == (16, 2)
    assert len(_importar(contexto, ruta)[1].notas) == 16


@pytest.mark.parametrize(
    ("partitura", "codigo"),
    [
        (_partitura([]), "midi_sin_notas"),
        (Partitura(ritmo=None, notas=[Nota(tick=0, duracion=1, midi=60)]), "midi_sin_notas"),
        (_partitura([(1 << 28, 1, 60)]), "midi_imposible"),
        (_partitura(MELODIA, tempo=1), "midi_imposible"),
    ],
)
def test_lo_que_no_se_puede_exportar_no_toca_el_archivo(tmp_path, partitura, codigo):
    ruta = tmp_path / "x.mid"
    ruta.write_bytes(b"lo que habia")
    with pytest.raises(ErrorTubos) as fallo:
        guardar_midi(ruta, "", partitura, 0)
    assert fallo.value.codigo == codigo
    assert ruta.read_bytes() == b"lo que habia"


def test_si_se_corta_al_guardar_queda_el_anterior(tmp_path, monkeypatch):
    ruta = tmp_path / "x.mid"
    ruta.write_bytes(b"lo que habia")

    def abrir(propia, *opciones, original=Path.open):
        archivo = original(propia, *opciones)
        archivo.write(b"a medias")

        def escribir(_):
            raise OSError(28, "No queda espacio")

        archivo.write = escribir
        return archivo

    with monkeypatch.context() as cambios:
        cambios.setattr(Path, "open", abrir)
        with pytest.raises(ErrorTubos) as fallo:
            guardar_midi(ruta, "", _partitura(MELODIA), 0)
    assert fallo.value.codigo == "midi_no_guardado"
    assert [r.name for r in tmp_path.iterdir()] == ["x.mid"]
    assert ruta.read_bytes() == b"lo que habia"


# ---- Archivos de otros programas


def _suena(nota, tiempo=0, canal=0, fuerza=64):
    return Message("note_on", note=nota, channel=canal, velocity=fuerza, time=tiempo)


def _calla(nota, tiempo=0, canal=0):
    return Message("note_off", note=nota, channel=canal, time=tiempo)


def _guardar(ruta, *pistas, resolucion=480, tipo=1):
    MidiFile(type=tipo, ticks_per_beat=resolucion, tracks=[MidiTrack(p) for p in pistas]).save(ruta)
    return ruta


def test_otra_resolucion_se_ajusta_y_se_dice(contexto, tmp_path):
    # Con 96 partes por negra todo es exacto. Con 1024, no.
    pista = [_suena(60, 48), _calla(60, 48), _suena(62), _calla(62, 97)]
    exacta = _importar(contexto, _guardar(tmp_path / "a.mid", pista, resolucion=96))[1]
    assert _como_tuplas(exacta.notas) == [(240, 240, 60), (480, 485, 62)]
    assert exacta.ajustadas == 0
    otra = _importar(contexto, _guardar(tmp_path / "b.mid", pista, resolucion=1024))[1]
    assert _como_tuplas(otra.notas) == [(23, 22, 60), (45, 45, 62)]
    assert otra.ajustadas == 2


def test_velocidad_cero_sin_final_y_sin_duracion(contexto, tmp_path):
    pista = [
        *(_suena(60), _suena(60, 100, fuerza=0)),
        *(_suena(62), _calla(62)),
        _suena(64, 20),
        # Un final sin su nota no estorba.
        _calla(70, 5000),
    ]
    leida = _importar(contexto, _guardar(tmp_path / "a.mid", pista))[1]
    assert _como_tuplas(leida.notas) == [(0, 100, 60), (100, 480, 62), (120, 480, 64)]
    assert leida.sin_final == 2


def test_se_elige_pista_y_canal_y_la_percusion_se_queda_fuera(contexto, tmp_path):
    ruta = _guardar(
        tmp_path / "grupo.mid",
        [MetaMessage("set_tempo", tempo=400_000), MetaMessage("set_tempo", tempo=500_000, time=9)],
        [
            MetaMessage("track_name", name="Todo"),
            *(_suena(48, canal=1), _calla(48, 480, canal=1)),
            *(_suena(72, canal=3), _calla(72, 480, canal=3)),
            *(_suena(36, canal=9), _calla(36, 480, canal=9)),
        ],
        [_suena(36, canal=9), _calla(36, 480, canal=9)],
    )
    lecturas_midi = LecturasMidi()
    leido = lecturas_midi.leer(contexto, ruta)
    assert leido.tempos == 2
    fichas = [(p.nombre, p.canal, p.notas, p.percusion, p.grave, p.agudo) for p in leido.pistas]
    assert fichas == [
        ("Todo", None, 2, 1, 48, 72),
        ("Todo", 2, 1, 0, 48, 48),
        ("Todo", 4, 1, 0, 72, 72),
        ("Pista 3", None, 0, 1, None, None),
    ]
    entera = lecturas_midi.leer_pista(leido.id, 0)
    assert (_como_tuplas(entera.notas), entera.percusion) == ([(0, 480, 48), (480, 480, 72)], 1)
    assert _como_tuplas(lecturas_midi.leer_pista(leido.id, 2).notas) == [(480, 480, 72)]
    for identificador, pista in ((leido.id, 4), (leido.id, -1), ("otro", 0)):
        with pytest.raises(ErrorTubos, match="ya no está abierto"):
            lecturas_midi.leer_pista(identificador, pista)


def test_las_que_coinciden_se_quedan_en_la_mas_larga(contexto, tmp_path):
    pista = [_suena(60), _suena(60, canal=1), _calla(60, 100), _calla(60, 100, canal=1)]
    leida = _importar(contexto, _guardar(tmp_path / "a.mid", pista))[1]
    assert (_como_tuplas(leida.notas), leida.repetidas) == ([(0, 200, 60)], 1)


def _escribir_a_mano(ruta, *pistas, resolucion=480, tipo=1):
    cabecera = struct.pack(">4sLhhh", b"MThd", 6, tipo, len(pistas), resolucion)
    trozos = [struct.pack(">4sL", b"MTrk", len(pista)) + pista for pista in pistas]
    ruta.write_bytes(cabecera + b"".join(trozos))
    return ruta


NOTA = b"\x00\x90\x3c\x40\x60\x80\x3c\x00"
FIN = b"\x00\xff\x2f\x00"


def test_los_metadatos_raros_no_mueven_las_notas_ni_impiden_abrirlo(contexto, tmp_path):
    raros = (
        b"\x60\xff\x60\x01\x07"  # Uno que no existe, un cuarto de negra después.
        b"\x60\xff\x59\x02\x0f\x05"  # Una armadura con quince sostenidos.
        b"\x00\xff\x54\x05\xff\xff\xff\xff\xff"  # Una hora imposible.
        b"\x00\xff\x58\x04\x04\xff\x18\x08"  # Un compás con un denominador enorme.
    )
    ruta = _escribir_a_mano(tmp_path / "raro.mid", raros + NOTA + FIN)
    leido, leida = _importar(contexto, ruta)
    assert _como_tuplas(leida.notas) == [(192, 96, 60)]
    assert leido.compases == []


def test_la_marca_vale_sin_tilde_y_en_otras_letras(contexto, tmp_path):
    for texto in ("Compás 1", "COMPAS 1", "Compás 1".encode().decode("latin-1")):
        pista = [MetaMessage("marker", text=texto, time=480), _suena(60), _calla(60, 10)]
        leida = _importar(contexto, _guardar(tmp_path / "a.mid", pista))[1]
        assert leida.notas[0].tick == 0, texto


MALOS = {
    "vacío": (b"", "no_es_midi"),
    "otra cosa": (b"RIFF" + bytes(100), "no_es_midi"),
    "solo la cabecera": (b"MThd", "midi_danado"),
    "sin pistas": (struct.pack(">4sLhhh", b"MThd", 6, 1, 0, 480), "midi_vacio"),
    "resolución cero": (struct.pack(">4sLhhh", b"MThd", 6, 1, 0, 0), "midi_danado"),
    "en segundos": (struct.pack(">4sLhhh", b"MThd", 6, 1, 0, -7640), "midi_sin_compases"),
    "enorme": (b"MThd" + bytes(TAMANO_MAXIMO), "midi_demasiado_grande"),
}


@pytest.mark.parametrize("caso", MALOS)
def test_cada_archivo_malo_se_explica(contexto, tmp_path, caso):
    contenido, codigo = MALOS[caso]
    ruta = tmp_path / "malo.mid"
    ruta.write_bytes(contenido)
    with pytest.raises(ErrorTubos) as fallo:
        LecturasMidi().leer(contexto, ruta)
    assert fallo.value.codigo == codigo
    assert "malo.mid" in fallo.value.mensaje
    assert fallo.value.solucion
    assert ruta.read_bytes() == contenido


def test_sin_acceso_y_solo_percusion(contexto, tmp_path):
    with pytest.raises(ErrorTubos) as fallo:
        LecturasMidi().leer(contexto, tmp_path / "no está.mid")
    assert fallo.value.codigo == "midi_sin_acceso"
    ruta = _guardar(tmp_path / "a.mid", [_suena(36, canal=9), _calla(36, 10, canal=9)])
    with pytest.raises(ErrorTubos) as fallo:
        LecturasMidi().leer(contexto, ruta)
    assert fallo.value.codigo == "midi_solo_percusion"


def test_danado_de_muchas_formas_se_lee_o_se_explica(contexto, tmp_path):
    """Nunca sale otro error, ni notas que no se puedan escribir."""
    ruta = tmp_path / "x.mid"
    guardar_midi(ruta, "Título", _partitura(ANACRUSA + MELODIA + PISADAS), 0)
    bueno = ruta.read_bytes()
    azar = random.Random(4)
    explicados = 0
    for vuelta in range(3000):
        malo = bytearray(bueno)
        if vuelta % 3 == 0:
            del malo[azar.randrange(4, len(malo)) :]
        for _ in range(azar.randrange(1, 6)):
            if len(malo) > 4:
                malo[azar.randrange(4, len(malo))] = azar.randrange(256)
        ruta.write_bytes(malo)
        try:
            _importar(contexto, ruta)
        except ErrorTubos as fallo:
            assert fallo.codigo.startswith("midi_"), fallo.codigo
            explicados += 1
    assert 1000 < explicados < 3000


def test_ni_muchas_notas_ni_muchas_pistas(contexto, tmp_path, monkeypatch):
    monkeypatch.setattr(lecturas, "NOTAS_MAXIMAS", 3)
    monkeypatch.setattr(lecturas, "PISTAS_MAXIMAS", 2)
    larga = [mensaje for _ in range(4) for mensaje in (_suena(60), _calla(60, 10))]
    corta = larga[:2]
    lecturas_midi = LecturasMidi()
    leido = lecturas_midi.leer(contexto, _guardar(tmp_path / "a.mid", larga, corta))
    assert [pista.cabe for pista in leido.pistas] == [False, True]
    with pytest.raises(ErrorTubos, match="4 notas, y se admiten 3"):
        lecturas_midi.leer_pista(leido.id, 0)
    assert len(lecturas_midi.leer_pista(leido.id, 1).notas) == 1
    with pytest.raises(ErrorTubos, match="más de 2 pistas"):
        lecturas_midi.leer(contexto, _guardar(tmp_path / "b.mid", corta, corta, corta))


def test_el_peor_archivo_admitido_no_se_eterniza_y_se_puede_cancelar(contexto, tmp_path):
    cuantas = (TAMANO_MAXIMO - 100) // 3
    ruta = _escribir_a_mano(tmp_path / "a.mid", b"\x00\x90\x3c\x40" + b"\x01\x3c\x40" * cuantas)
    antes = time.perf_counter()
    leido = LecturasMidi().leer(contexto, ruta)
    print(f"{cuantas} notas en {time.perf_counter() - antes:.1f} s")
    assert not leido.pistas[0].cabe
    # Un solo número que ocupa todo el archivo.
    antes = time.perf_counter()
    with pytest.raises(ErrorTubos, match="dañado"):
        LecturasMidi().leer(contexto, _escribir_a_mano(ruta, b"\xff" * (TAMANO_MAXIMO - 100)))
    assert time.perf_counter() - antes < 5

    cancelado = threading.Event()
    avances = []

    def avanzar(progreso, _):
        avances.append(progreso)
        if progreso > 0.2:
            cancelado.set()

    _escribir_a_mano(ruta, b"\x00\x90\x3c\x40" + b"\x01\x3c\x40" * cuantas)
    with pytest.raises(TrabajoCancelado):
        LecturasMidi().leer(ContextoTrabajo(tmp_path, cancelado, avanzar), ruta)
    assert avances[-1] < 0.3
