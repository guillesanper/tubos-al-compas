"""De la partitura de una canción a su escena."""

from collections.abc import Sequence

from tubos.contratos import Escena, Partitura, Tubo
from tubos.musica import escena
from tubos.musica.compases import CambioCompas
from tubos.musica.ritmo import situar_cuadricula, tipo_de_compas
from tubos.musica.tempo import CambioTempo, MapaTempo


def componer_escena(
    titulo: str, tubos: Sequence[Tubo], partitura: Partitura, duracion: float, semitonos: int = 0
) -> Escena:
    """`duracion` es la del audio. Sin ritmo, la escena solo tiene los tubos.

    Las notas están en el tono original de la canción. `semitonos` es lo transportado que está
    el audio que se oye. Las que entonces no tienen tubo no entran en la escena.
    """
    ritmo = partitura.ritmo
    if ritmo is None:
        return Escena(
            titulo=titulo, duracion=duracion, tubos=list(tubos), golpes=[], pulsos=[], compases=[]
        )
    tipo = tipo_de_compas(ritmo)
    desplazo, previos = situar_cuadricula(ritmo)
    alturas = {tubo.midi for tubo in tubos}
    return escena.construir_escena(
        titulo=titulo,
        tubos=tubos,
        # Aquí los ticks se cuentan desde el principio de la cuadrícula.
        notas=[
            escena.Nota(nota.tick + previos * tipo.ticks, nota.midi + semitonos)
            for nota in partitura.notas
            if nota.midi + semitonos in alturas
        ],
        tempo=MapaTempo([CambioTempo(0, ritmo.negras_por_minuto)]),
        compases=[CambioCompas(0, tipo)],
        duracion=duracion,
        desplazo=desplazo,
        compases_previos=previos,
    )
