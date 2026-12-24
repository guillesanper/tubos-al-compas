import pytest
from tubos.servidor.rangos import RangoImposible, interpretar_rango


@pytest.mark.parametrize(
    ("cabecera", "esperado"),
    [
        (None, None),
        ("bytes=0-", (0, 99)),
        ("bytes=10-19", (10, 19)),
        ("bytes=90-500", (90, 99)),
        ("bytes=-5", (95, 99)),
        ("bytes=-500", (0, 99)),
        ("bytes=-", None),
        ("bytes=20-10", None),
        ("bytes=0-1,5-6", None),
        ("otra=0-1", None),
    ],
)
def test_rangos(cabecera, esperado):
    assert interpretar_rango(cabecera, 100) == esperado


@pytest.mark.parametrize("cabecera", ["bytes=100-", "bytes=-0"])
def test_rangos_imposibles(cabecera):
    with pytest.raises(RangoImposible):
        interpretar_rango(cabecera, 100)
