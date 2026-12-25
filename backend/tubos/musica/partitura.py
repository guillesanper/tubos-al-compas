"""De la partitura de una canción a su escena."""

from collections.abc import Sequence

from tubos.contratos import Escena, Partitura, Tubo
from tubos.musica import escena
from tubos.musica.compases import CambioCompas
from tubos.musica.ritmo import situar_cuadricula, tipo_de_compas
from tubos.musica.tempo import CambioTempo, MapaTempo


def componer_escena(
    titulo: str, tubos: Sequence[Tubo], partitura: Partitura, duracion: float
) -> Escena:
    """`duracion` es la del audio. Sin ritmo, la escena solo tiene los tubos."""
    ritmo = partitura.ritmo
    if ritmo is None:
        return Escena(
            titulo=titulo, duracion=duracion, tubos=list(tubos), golpes=[], pulsos=[], compases=[]
        )
    tipo = tipo_de_compas(ritmo)
    desplazo, previos = situar_cuadricula(ritmo)
    return escena.construir_escena(
        titulo=titulo,
        tubos=tubos,
        # Aquí los ticks se cuentan desde el principio de la cuadrícula.
        notas=[escena.Nota(n.tick + previos * tipo.ticks, n.midi) for n in partitura.notas],
        tempo=MapaTempo([CambioTempo(0, ritmo.negras_por_minuto)]),
        compases=[CambioCompas(0, tipo)],
        duracion=duracion,
        desplazo=desplazo,
        compases_previos=previos,
    )
