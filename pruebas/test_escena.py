import pytest
from pydantic import ValidationError
from tubos.contratos import Escena, Golpe, Pulso
from tubos.errores import ErrorTubos
from tubos.instrumentos.tubos import crear_tubos, tubos_diatonicos
from tubos.musica.compases import CambioCompas, TipoCompas
from tubos.musica.escena import Nota, construir_escena
from tubos.musica.tempo import CambioTempo, MapaTempo


def _construir(notas, duracion=3, **opciones):
    # 6/8 con la negra con puntillo a 60 y, desde el segundo compás, a 120.
    return construir_escena(
        titulo="Prueba",
        tubos=tubos_diatonicos(),
        notas=notas,
        tempo=MapaTempo([CambioTempo(0, 90), CambioTempo(1440, 180)]),
        compases=[CambioCompas(0, TipoCompas(6, 8))],
        duracion=duracion,
        **opciones,
    )


def _escena(**cambios):
    datos = {
        "titulo": "Prueba",
        "duracion": 2,
        "tubos": tubos_diatonicos(),
        "golpes": [],
        "pulsos": [],
        "compases": [],
    }
    return Escena(**(datos | cambios))


def test_los_ocho_tubos():
    tubos = tubos_diatonicos()
    assert [tubo.midi for tubo in tubos] == [60, 62, 64, 65, 67, 69, 71, 72]
    assert [tubo.nombre for tubo in tubos] == ["Do", "Re", "Mi", "Fa", "Sol", "La", "Si", "Do'"]
    assert tubos[0].color == tubos[-1].color
    assert len({tubo.color for tubo in tubos}) == 7


def test_todos_los_tubos_se_distinguen_por_su_nombre():
    tubos = crear_tubos(range(84, 47, -1))
    assert [tubo.midi for tubo in tubos] == list(range(48, 85))
    assert len({tubo.nombre for tubo in tubos}) == 37
    assert [tubos[i].nombre for i in (0, 1, 12, 13, 24, 36)] == [
        "Do3", "Do#3", "Do", "Do#", "Do'", "Do''"
    ]  # fmt: skip
    # Cada nota tiene el mismo color en todas las octavas y distinto de las demás.
    assert len({tubo.color for tubo in tubos}) == 12
    assert all(tubo.color == tubos[i % 12].color for i, tubo in enumerate(tubos))


def test_longitudes_inversas_a_la_frecuencia():
    longitudes = [tubo.longitud for tubo in tubos_diatonicos()]
    assert longitudes[0] == 1
    assert longitudes[-1] == pytest.approx(0.5)
    assert longitudes[4] == pytest.approx(261.626 / 391.995, abs=1e-5)
    assert longitudes == sorted(longitudes, reverse=True)


def test_construye_la_escena_en_segundos():
    escena = _construir([Nota(1440, 67), Nota(0, 64), Nota(0, 60)])
    assert escena.duracion == pytest.approx(3)
    assert [(g.t, g.midi) for g in escena.golpes] == [(0, 60), (0, 64), (pytest.approx(2), 67)]
    assert [p.t for p in escena.pulsos] == pytest.approx([0, 1, 2, 2.5])
    assert [p.numero for p in escena.pulsos] == [1, 2, 1, 2]
    assert [c.t for c in escena.compases] == pytest.approx([0, 2])
    assert [c.numero for c in escena.compases] == [1, 2]


def test_la_escena_sobrevive_a_json():
    escena = _construir([Nota(0, 60), Nota(733, 72)])
    assert Escena.model_validate_json(escena.model_dump_json()) == escena


@pytest.mark.parametrize(
    ("notas", "duracion", "codigo"),
    [([Nota(0, 61)], 3, "nota_sin_tubo"), ([], 0, "cancion_vacia")],
)
def test_rechaza_canciones_no_validas(notas, duracion, codigo):
    with pytest.raises(ErrorTubos) as error:
        _construir(notas, duracion)
    assert error.value.codigo == codigo


def test_la_cuadricula_empieza_antes_que_el_audio():
    # El tick 0 cae medio segundo antes del audio, y el compás 1 es el segundo.
    notas = [Nota(tick, 60) for tick in (0, 240, 480, 1440, 2880)]
    escena = _construir(notas, duracion=2.4, desplazo=-0.5, compases_previos=1)
    assert escena.duracion == 2.4
    # Las dos primeras caen antes del audio y la última, después. La anacrusa se queda.
    assert [g.t for g in escena.golpes] == pytest.approx([1 / 6, 1.5])
    assert [(p.t, p.numero) for p in escena.pulsos] == [(1.5, 1), (2.0, 2)]
    assert [(c.t, c.numero) for c in escena.compases] == [(1.5, 1)]


def test_el_audio_dura_mas_que_la_ultima_nota():
    escena = _construir([Nota(0, 60)], duracion=5.2)
    assert escena.duracion == 5.2
    assert [p.t for p in escena.pulsos] == pytest.approx([0, 1, 2, 2.5, 3, 3.5, 4, 4.5, 5])


def test_un_golpe_en_el_segundo_cero_no_se_pierde_al_redondear():
    # 0,1 + 0,2 no es exactamente 0,3: aquí el tick 1440 caería en -5,6e-17.
    escena = construir_escena(
        titulo="Prueba",
        tubos=tubos_diatonicos(),
        notas=[Nota(480 * 3, 60)],
        tempo=MapaTempo([CambioTempo(0, 600)]),
        compases=[CambioCompas(0, TipoCompas(3, 4))],
        duracion=1,
        desplazo=-(0.1 + 0.2),
        compases_previos=1,
    )
    assert escena.golpes[0].t == escena.compases[0].t == 0


def test_lo_que_cae_justo_al_final_no_entra():
    escena = _construir([Nota(2880, 60)], duracion=3)
    assert escena.golpes == []
    assert max(p.t for p in escena.pulsos) == pytest.approx(2.5)


@pytest.mark.parametrize(
    "cambios",
    [
        {"duracion": 0},
        {"tubos": []},
        {"tubos": tubos_diatonicos() * 2},
        {"golpes": [Golpe(t=0, midi=61)]},
        {"golpes": [Golpe(t=1, midi=60), Golpe(t=0, midi=60)]},
        {"pulsos": [Pulso(t=3, numero=1)]},
    ],
)
def test_el_contrato_rechaza_escenas_incoherentes(cambios):
    with pytest.raises(ValidationError):
        _escena(**cambios)
