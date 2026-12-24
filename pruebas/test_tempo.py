import pytest
from tubos.errores import ErrorTubos
from tubos.musica.tempo import CambioTempo, MapaTempo


def test_tempo_constante():
    mapa = MapaTempo([CambioTempo(0, 120)])
    assert mapa.a_segundos(0) == 0
    assert mapa.a_segundos(480) == pytest.approx(0.5)
    assert mapa.a_ticks(0.5) == 480


def test_cambios_de_tempo():
    # 2 negras a 120 (1 s), 2 negras a 60 (2 s) y el resto a 240.
    mapa = MapaTempo([CambioTempo(0, 120), CambioTempo(960, 60), CambioTempo(1920, 240)])
    esperados = {480: 0.5, 960: 1, 1440: 2, 1920: 3, 2400: 3.25}
    for tick, segundos in esperados.items():
        assert mapa.a_segundos(tick) == pytest.approx(segundos)
        assert mapa.a_ticks(segundos) == tick


def test_ida_y_vuelta_sin_perder_ticks():
    mapa = MapaTempo([CambioTempo(0, 97.3), CambioTempo(1111, 63.7), CambioTempo(5003, 181.9)])
    ticks = [*range(6000), 480 * 100_000]
    assert [mapa.a_ticks(mapa.a_segundos(tick)) for tick in ticks] == ticks


def test_devuelve_el_tick_mas_cercano():
    mapa = MapaTempo([CambioTempo(0, 125)])  # 1 ms por tick
    assert mapa.a_ticks(0.0104) == 10
    assert mapa.a_ticks(0.0106) == 11


@pytest.mark.parametrize(
    ("cambios", "codigo"),
    [
        ([], "tempo_sin_inicio"),
        ([CambioTempo(10, 120)], "tempo_sin_inicio"),
        ([CambioTempo(0, 120), CambioTempo(0, 90)], "tempo_desordenado"),
        ([CambioTempo(0, 0)], "tempo_no_valido"),
        ([CambioTempo(0, float("nan"))], "tempo_no_valido"),
    ],
)
def test_rechaza_mapas_no_validos(cambios, codigo):
    with pytest.raises(ErrorTubos) as error:
        MapaTempo(cambios)
    assert error.value.codigo == codigo


def test_rechaza_posiciones_no_validas():
    mapa = MapaTempo([CambioTempo(0, 120)])
    with pytest.raises(ValueError):
        mapa.a_segundos(-1)
    for segundos in (-0.1, float("inf"), float("nan")):
        with pytest.raises(ValueError):
            mapa.a_ticks(segundos)
