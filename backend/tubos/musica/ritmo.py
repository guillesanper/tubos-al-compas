"""Ritmo de una canción de tempo fijo: dónde cae la cuadrícula y cómo se afina el tempo.

Marcar el ritmo a mano solo da el tempo aproximado. Para que no se vaya al cabo de unos
minutos se marca además el principio de otro compás: entre los dos hay un número entero de
compases, y el tempo sale de dividir. Cuanto más lejos está, más exacto queda, pero hay que
saber cuántos compases hay hasta él. Por eso se empieza por uno cercano.
"""

from math import ceil

from tubos.contratos import Ritmo
from tubos.errores import ErrorTubos
from tubos.musica.compases import TipoCompas
from tubos.musica.tempo import TICKS_POR_NEGRA

ERROR_AL_MARCAR = 0.06
"""Segundos que pueden equivocarse, entre las dos, dos marcas hechas a mano."""
_DUDA_MAXIMA = 0.25
"""En compases. Con más, no está claro a cuál corresponde la marca."""


def tipo_de_compas(ritmo: Ritmo) -> TipoCompas:
    return TipoCompas(ritmo.numerador, ritmo.denominador)


def segundos_por_compas(ritmo: Ritmo) -> float:
    return tipo_de_compas(ritmo).ticks * 60 / (ritmo.negras_por_minuto * TICKS_POR_NEGRA)


def situar_cuadricula(ritmo: Ritmo) -> tuple[float, int]:
    """Segundo en el que cae el tick 0 y cuántos compases enteros hay hasta el compás 1.

    La cuadrícula se alarga hacia atrás hasta cubrir el principio del audio.
    """
    compas = segundos_por_compas(ritmo)
    # Sin quitar el redondeo, un compás 1 que empieza justo en otro añadiría uno de más.
    previos = max(0, ceil(ritmo.compas_1 / compas - 1e-9))
    return ritmo.compas_1 - previos * compas, previos


def ajustar_tempo(ritmo: Ritmo, otro_compas: float) -> Ritmo:
    """El mismo ritmo, con el tempo que hace que en `otro_compas` empiece un compás."""
    compas = segundos_por_compas(ritmo)
    distancia = otro_compas - ritmo.compas_1
    if distancia < compas / 2:
        raise ErrorTubos(
            "marca_demasiado_cerca",
            "Esa marca tiene que estar después del compás 1.",
            "Avanza hasta el principio de otro compás y márcalo.",
        )
    margen = ERROR_AL_MARCAR / distancia
    if margen > 2 * ritmo.margen:
        raise ErrorTubos(
            "marca_poco_exacta",
            "El tempo ya es más exacto de lo que saldría con esa marca.",
            "Marca uno más alejado del compás 1. Para empezar de nuevo, marca el ritmo otra vez.",
        )
    alcance = _DUDA_MAXIMA * compas / ritmo.margen
    if distancia > alcance:
        limite = int(ritmo.compas_1 + alcance)
        raise ErrorTubos(
            "marca_demasiado_lejos",
            "Con este tempo todavía no se sabe cuántos compases hay hasta ahí.",
            f"Marca antes uno más cercano, como mucho en {limite // 60}:{limite % 60:02}, "
            "y después este.",
        )
    compases = round(distancia / compas)
    if abs(distancia / compas - compases) > _DUDA_MAXIMA:
        raise ErrorTubos(
            "marca_no_encaja",
            "Esa marca no coincide con el principio de ningún compás.",
            "Comprueba el compás 1, el tipo de compás y el tempo. Si la canción acelera o frena, "
            "no puede encajar con un tempo fijo.",
        )
    exacto = ritmo.negras_por_minuto * compases * compas / distancia
    return ritmo.model_copy(update={"negras_por_minuto": exacto, "margen": margen})
