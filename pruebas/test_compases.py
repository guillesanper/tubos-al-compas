import pytest
from tubos.errores import ErrorTubos
from tubos.musica.compases import CambioCompas, PosicionPulso, TipoCompas, recorrer_pulsos


@pytest.mark.parametrize(
    ("numerador", "denominador", "pulsos", "ticks_por_pulso", "ticks"),
    [
        (4, 4, 4, 480, 1920),
        (3, 4, 3, 480, 1440),
        (2, 2, 2, 960, 1920),
        (3, 8, 3, 240, 720),
        (7, 8, 7, 240, 1680),
        (6, 8, 2, 720, 1440),
        (9, 8, 3, 720, 2160),
        (12, 8, 4, 720, 2880),
    ],
)
def test_pulsos_de_cada_compas(numerador, denominador, pulsos, ticks_por_pulso, ticks):
    tipo = TipoCompas(numerador, denominador)
    assert (tipo.pulsos, tipo.ticks_por_pulso, tipo.ticks) == (pulsos, ticks_por_pulso, ticks)


def test_recorre_los_pulsos_con_cambio_de_compas():
    cambios = [CambioCompas(0, TipoCompas(2, 4)), CambioCompas(960, TipoCompas(6, 8))]
    assert list(recorrer_pulsos(cambios, 960 + 2 * 1440)) == [
        PosicionPulso(0, 1, 1),
        PosicionPulso(480, 1, 2),
        PosicionPulso(960, 2, 1),
        PosicionPulso(1680, 2, 2),
        PosicionPulso(2400, 3, 1),
        PosicionPulso(3120, 3, 2),
    ]


def test_el_final_puede_cortar_un_compas_o_llegar_antes_que_un_cambio():
    cambios = [CambioCompas(0, TipoCompas(4, 4)), CambioCompas(1920, TipoCompas(3, 4))]
    assert [p.tick for p in recorrer_pulsos(cambios, 961)] == [0, 480, 960]
    assert [p.tick for p in recorrer_pulsos(cambios, 960)] == [0, 480]


@pytest.mark.parametrize(("numerador", "denominador"), [(0, 4), (4, 3), (4, 0), (4, 64)])
def test_rechaza_compases_no_validos(numerador, denominador):
    with pytest.raises(ErrorTubos):
        TipoCompas(numerador, denominador)


@pytest.mark.parametrize(
    ("ticks", "codigo"),
    [
        ([], "compas_sin_inicio"),
        ([480], "compas_sin_inicio"),
        ([0, 0], "compases_desordenados"),
        ([0, 480], "cambio_a_mitad_de_compas"),
    ],
)
def test_rechaza_cambios_no_validos(ticks, codigo):
    cambios = [CambioCompas(tick, TipoCompas(4, 4)) for tick in ticks]
    with pytest.raises(ErrorTubos) as error:
        list(recorrer_pulsos(cambios, 1920))
    assert error.value.codigo == codigo
