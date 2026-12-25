"""Escena densa e inventada para medir el motor de dibujo.

Uso: uv run python herramientas/escena_de_medida.py
"""

import json
from pathlib import Path

from tubos.contratos import Tubo
from tubos.instrumentos.tubos import crear_tubos, tubos_diatonicos
from tubos.musica.compases import CambioCompas, TipoCompas
from tubos.musica.escena import Nota, construir_escena
from tubos.musica.tempo import CambioTempo, MapaTempo

CARPETA = Path(__file__).parents[1] / "frontend" / "medida"
NEGRA = 480
COMPASES = 32


def escribir(destino: Path, tubos: list[Tubo]) -> None:
    final = COMPASES * 4 * NEGRA
    # Corcheas que suben y bajan, con un acorde de tres notas en cada blanca.
    cantidad = len(tubos)
    subida_y_bajada = [*range(cantidad), *range(cantidad - 2, 0, -1)]
    notas = set()
    for i, tick in enumerate(range(0, final, NEGRA // 2)):
        grado = subida_y_bajada[i % len(subida_y_bajada)]
        notas.add((tick, grado))
        if i % 4 == 0:
            notas |= {(tick, (grado + 2) % cantidad), (tick, (grado + 4) % cantidad)}
    tempo = MapaTempo([CambioTempo(0, 120), CambioTempo(final // 2, 96)])
    escena = construir_escena(
        titulo="Escena de medida",
        tubos=tubos,
        notas=[Nota(tick, tubos[grado].midi) for tick, grado in notas],
        tempo=tempo,
        compases=[CambioCompas(0, TipoCompas(4, 4))],
        duracion=tempo.a_segundos(final),
    )
    texto = json.dumps(escena.model_dump(mode="json"), ensure_ascii=False)
    destino.write_text(texto + "\n", encoding="utf-8", newline="\n")


def main() -> None:
    escribir(CARPETA / "escena.json", tubos_diatonicos())
    escribir(CARPETA / "escena-13.json", crear_tubos(range(60, 73)))


if __name__ == "__main__":
    main()
