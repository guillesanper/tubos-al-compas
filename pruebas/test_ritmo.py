import json
import urllib.request
import wave
from functools import partial
from pathlib import Path

import numpy as np
import pytest
from tubos.contratos import Nota, Partitura, Ritmo
from tubos.errores import ErrorTubos
from tubos.instrumentos.tubos import tubos_diatonicos
from tubos.musica.partitura import componer_escena
from tubos.musica.ritmo import ajustar_tempo, segundos_por_compas, situar_cuadricula


def _ritmo(**cambios):
    datos = {"negras_por_minuto": 120, "numerador": 4, "denominador": 4, "compas_1": 0}
    return Ritmo(**({"margen": 0.015} | datos | cambios))


def _componer(ritmo, notas=(), duracion=10):
    partitura = Partitura(ritmo=ritmo, notas=list(notas))
    return componer_escena("Prueba", tubos_diatonicos(), partitura, duracion)


@pytest.mark.parametrize(
    ("compas_1", "esperado"), [(0, (0, 0)), (0.7, (-1.3, 1)), (2, (0, 1)), (4.5, (-1.5, 3))]
)
def test_la_cuadricula_cubre_el_principio_del_audio(compas_1, esperado):
    desplazo, previos = situar_cuadricula(_ritmo(compas_1=compas_1))
    assert (desplazo, previos) == (pytest.approx(esperado[0], abs=1e-9), esperado[1])


def test_las_notas_siguen_al_compas_1_y_se_conserva_la_anacrusa():
    notas = [Nota(tick=tick, duracion=240, midi=60) for tick in (-480, 0, 960)]
    for compas_1 in (0.7, 2, 2.1):
        escena = _componer(_ritmo(compas_1=compas_1), notas)
        assert [g.t for g in escena.golpes] == pytest.approx(
            [compas_1 - 0.5, compas_1, compas_1 + 1]
        )
        assert escena.compases[0].t == escena.pulsos[0].t == pytest.approx(compas_1)
        assert escena.compases[0].numero == 1
    # Sin sitio antes del compás 1, la anacrusa queda fuera del audio.
    assert len(_componer(_ritmo(), notas).golpes) == 2


def test_sin_ritmo_solo_hay_tubos():
    escena = _componer(None, duracion=61.7)
    assert (escena.duracion, len(escena.tubos)) == (61.7, 8)
    assert escena.golpes == escena.pulsos == escena.compases == []


@pytest.mark.parametrize(
    ("numerador", "denominador", "pulsos"), [(2, 4, 2), (3, 4, 3), (4, 4, 4), (6, 8, 2)]
)
def test_los_compases_que_se_ofrecen(numerador, denominador, pulsos):
    escena = _componer(_ritmo(numerador=numerador, denominador=denominador), duracion=20)
    assert max(p.numero for p in escena.pulsos) == pulsos


def _marcar_como_un_usuario(azar, tempo, compas_1, duracion, numerador, denominador):
    """Marca el ritmo a mano y después compases cada vez más lejanos, hasta el último.

    Cada marca falla hasta 20 ms, y el tempo a mano, hasta el 1,5 %.
    """

    def marcar(segundos):
        return max(0, segundos + azar.uniform(-0.02, 0.02))

    verdadero = _ritmo(
        negras_por_minuto=tempo, compas_1=compas_1, numerador=numerador, denominador=denominador
    )
    compas = segundos_por_compas(verdadero)
    ultimo = int((duracion - compas_1) / compas)
    ritmo = verdadero.model_copy(
        update={
            "negras_por_minuto": tempo * azar.uniform(0.985, 1.015),
            "compas_1": marcar(compas_1),
            "margen": 0.015,
        }
    )
    marcas = 0
    while True:
        # Un poco antes de donde diría la pantalla.
        alcance = 0.25 * segundos_por_compas(ritmo) / ritmo.margen * 0.95
        n = min(ultimo, int(alcance / compas))
        ritmo = ajustar_tempo(ritmo, marcar(compas_1 + n * compas))
        marcas += 1
        if n == ultimo:
            return verdadero, ritmo, marcas


@pytest.mark.parametrize(("numerador", "denominador"), [(2, 4), (3, 4), (4, 4), (6, 8)])
def test_el_ultimo_pulso_de_una_cancion_de_4_minutos_queda_en_su_sitio(numerador, denominador):
    azar = np.random.default_rng(1)
    errores, veces = [], []
    for _ in range(100):
        verdadero, ritmo, marcas = _marcar_como_un_usuario(
            azar, 97.3, azar.uniform(0.05, 9), 240, numerador, denominador
        )
        bueno, sacado = (_componer(r, duracion=240).pulsos for r in (verdadero, ritmo))
        cuantos = min(len(bueno), len(sacado))
        assert abs(len(bueno) - len(sacado)) <= 1
        errores.append(
            max(abs(a.t - b.t) for a, b in zip(bueno[:cuantos], sacado[:cuantos], strict=True))
        )
        veces.append(marcas)
    print(f"Error máximo de {max(errores) * 1000:.1f} ms, con {max(veces)} marcas como mucho")
    assert max(errores) < 0.030
    assert max(veces) <= 3


@pytest.mark.parametrize(
    ("ritmo", "marca", "codigo"),
    [
        (_ritmo(compas_1=5), 4, "marca_demasiado_cerca"),
        (_ritmo(compas_1=5), 5.1, "marca_demasiado_cerca"),
        # Al 1,5 % de error solo están claros los compases de los primeros 33 segundos.
        (_ritmo(), 60, "marca_demasiado_lejos"),
        (_ritmo(), 21, "marca_no_encaja"),
        (_ritmo(margen=0.0003), 10, "marca_poco_exacta"),
    ],
)
def test_una_marca_que_no_sirve_se_explica(ritmo, marca, codigo):
    with pytest.raises(ErrorTubos) as error:
        ajustar_tempo(ritmo, marca)
    assert error.value.codigo == codigo
    if codigo == "marca_demasiado_lejos":
        assert "0:33" in error.value.solucion


def test_por_el_puente(puente):
    ritmo = _ritmo().model_dump()
    ajustado = puente.ajustar_tempo(ritmo, 20.2)["datos"]
    assert ajustado["negras_por_minuto"] == pytest.approx(120 * 20 / 20.2)
    componer = partial(puente.componer_escena, "Mía", 30, {"ritmo": ajustado, "notas": []}, 0)
    escena = componer({"tubos": [60, 48, 61]})["datos"]
    assert [tubo["nombre"] for tubo in escena["tubos"]] == ["Do3", "Do", "Do#"]
    for malos in ([], [60, 60], [47], [85]):
        assert componer({"tubos": malos})["error"]
    assert escena["titulo"] == "Mía"
    assert escena["compases"][10]["t"] == pytest.approx(20.2)
    assert puente.ajustar_tempo(ritmo, 1000)["error"]["codigo"] == "marca_demasiado_lejos"


def test_la_onda_llega_con_un_minimo_y_un_maximo_por_tramo(
    puente, elegidas, importar_por_puente, tmp_path
):
    # 1,0125 segundos: el último tramo queda a medias. Un golpe solo en el canal derecho.
    muestras = np.zeros((48_600, 2), "<i2")
    muestras[24_000:24_010, 1] = 25_600
    muestras[24_010:24_020, 1] = -12_800
    ruta = tmp_path / "golpe.wav"
    with wave.open(str(ruta), "wb") as archivo:
        archivo.setparams((2, 2, 48_000, 0, "NONE", ""))
        archivo.writeframes(muestras.tobytes())
    elegidas.append(ruta)
    job_id = importar_por_puente()["datos"]["job_id"]
    while (trabajo := puente._trabajos.consultar(job_id)).estado in ("pendiente", "en_curso"):
        pass
    onda = trabajo.resultado["onda"]
    with urllib.request.urlopen(onda["direccion"], timeout=5) as respuesta:
        tramos = np.frombuffer(respuesta.read(), "i1").reshape(-1, 2)
    assert onda["tramos_por_segundo"] == 200
    assert len(tramos) == 203
    assert tramos[100].tolist() == [-50, 100]
    assert np.count_nonzero(tramos) == 2


CASOS = json.loads(Path(__file__).with_name("casos_de_ritmo.json").read_text("utf-8"))


@pytest.mark.parametrize("caso", CASOS)
def test_los_ticks_caen_en_el_segundo_que_dice_la_tabla(caso):
    """La interfaz hace la misma cuenta y se prueba con la misma tabla: ritmo/cuentas.test.ts."""
    nota = Nota(tick=caso["tick"], duracion=1, midi=60)
    [golpe] = _componer(Ritmo(**caso["ritmo"]), [nota], duracion=300).golpes
    assert golpe.t == pytest.approx(caso["segundos"], abs=1e-9)


def test_solo_entran_las_notas_que_tienen_tubo_en_el_tono_que_se_oye():
    notas = [Nota(tick=i * 480, duracion=480, midi=midi) for i, midi in enumerate((60, 61, 74))]
    partitura = Partitura(ritmo=_ritmo(), notas=notas)
    for semitonos, esperadas in ((0, [60]), (-2, [72]), (-1, [60]), (1, [62])):
        escena = componer_escena("Prueba", tubos_diatonicos(), partitura, 10, semitonos)
        assert [golpe.midi for golpe in escena.golpes] == esperadas
