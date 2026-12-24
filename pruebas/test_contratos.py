from tubos.contratos.generar import DESTINO, generar
from tubos.rutas import raiz


def test_los_tipos_de_typescript_estan_al_dia():
    actual = (raiz() / DESTINO).read_text(encoding="utf-8")
    assert actual == generar(), "Ejecuta: uv run python -m tubos.contratos.generar"
