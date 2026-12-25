"""Los archivos MIDI que ha elegido el usuario y lo que se puede importar de ellos."""

import secrets
from dataclasses import dataclass
from pathlib import Path

from tubos.contratos import MidiLeido, Nota, NotasMidi, PistaMidi
from tubos.errores import ErrorTubos
from tubos.midi.lectura import ArchivoLeido, NotaLeida, leer_midi, separar_percusion
from tubos.musica.tempo import TICKS_POR_NEGRA
from tubos.trabajos.contexto import ContextoTrabajo

NOTAS_MAXIMAS = 5000
"""Por pista. Una melodía de diez minutos a corcheas rápidas no llega."""

PISTAS_MAXIMAS = 200
"""Contando los canales. Son las que se pueden elegir de una lista."""


@dataclass(frozen=True)
class _Opcion:
    ficha: PistaMidi
    notas: list[NotaLeida]


class LecturasMidi:
    """Guarda el último archivo leído, para que por el puente solo vaya la pista elegida."""

    def __init__(self) -> None:
        self._ultimo: tuple[str, ArchivoLeido, list[_Opcion]] | None = None

    def leer(self, contexto: ContextoTrabajo, origen: Path) -> MidiLeido:
        archivo = leer_midi(contexto, origen)
        opciones = _opciones(archivo)
        if not any(opcion.ficha.notas for opcion in opciones):
            raise _sin_notas(archivo.nombre, con_percusion=bool(opciones))
        if len(opciones) > PISTAS_MAXIMAS:
            raise ErrorTubos(
                "midi_demasiadas_pistas",
                f"«{archivo.nombre}» tiene más de {PISTAS_MAXIMAS} pistas.",
                "Ábrelo con otro programa y exporta solo la que necesitas.",
            )
        identificador = secrets.token_urlsafe(16)
        self._ultimo = identificador, archivo, opciones
        return MidiLeido(
            id=identificador,
            nombre=archivo.nombre,
            pistas=[opcion.ficha for opcion in opciones],
            maximo=NOTAS_MAXIMAS,
            tempos=len(archivo.tempos),
            compases=archivo.compases,
        )

    def leer_pista(self, identificador: str, pista: int) -> NotasMidi:
        ultimo = self._ultimo
        if ultimo is None or ultimo[0] != identificador or not 0 <= pista < len(ultimo[2]):
            raise ErrorTubos(
                "midi_desconocido",
                "Ese archivo MIDI ya no está abierto.",
                "Vuelve a importarlo.",
            )
        _, archivo, opciones = ultimo
        opcion = opciones[pista]
        if not opcion.ficha.cabe:
            raise ErrorTubos(
                "midi_demasiadas_notas",
                f"Esa pista tiene {opcion.ficha.notas} notas, y se admiten {NOTAS_MAXIMAS}.",
                "Elige otra, o divídela con otro programa.",
            )
        return _colocar(archivo, opcion.notas)


def _sin_notas(nombre: str, con_percusion: bool) -> ErrorTubos:
    if con_percusion:
        return ErrorTubos(
            "midi_solo_percusion",
            f"«{nombre}» solo tiene percusión, y sus golpes no son notas de una melodía.",
            "Elige un archivo que tenga la melodía.",
        )
    return ErrorTubos(
        "midi_vacio",
        f"«{nombre}» no tiene ninguna nota.",
        "Elige otro, o comprueba con otro programa que tiene algo escrito.",
    )


def _opciones(archivo: ArchivoLeido) -> list[_Opcion]:
    """Cada pista con notas y, si tiene varios instrumentos, también cada uno de sus canales."""
    opciones = []
    for numero, pista in enumerate(archivo.pistas, start=1):
        if not pista.notas:
            continue
        nombre = pista.nombre or f"Pista {numero}"
        opciones.append(_crear_opcion(nombre, None, pista.notas))
        melodicas, _ = separar_percusion(pista.notas)
        canales = sorted({nota.canal for nota in melodicas})
        if len(canales) > 1:
            for canal in canales:
                propias = [nota for nota in melodicas if nota.canal == canal]
                opciones.append(_crear_opcion(nombre, canal + 1, propias))
    return opciones


def _crear_opcion(nombre: str, canal: int | None, notas: list[NotaLeida]) -> _Opcion:
    melodicas, percusion = separar_percusion(notas)
    alturas = [nota.midi for nota in melodicas]
    ficha = PistaMidi(
        nombre=nombre,
        canal=canal,
        notas=len(melodicas),
        percusion=percusion,
        grave=min(alturas, default=None),
        agudo=max(alturas, default=None),
        cabe=len(melodicas) <= NOTAS_MAXIMAS,
    )
    return _Opcion(ficha, notas)


def _colocar(archivo: ArchivoLeido, leidas: list[NotaLeida]) -> NotasMidi:
    """Las pasa a ticks de la aplicación, contados desde el compás 1."""
    melodicas, percusion = separar_percusion(leidas)
    por_negra = archivo.ticks_por_negra
    origen = archivo.compas_1 or 0

    def situar(tick: int) -> int:
        """El tick más cercano, sin pasar por decimales."""
        return (2 * (tick - origen) * TICKS_POR_NEGRA + por_negra) // (2 * por_negra)

    def es_exacto(tick: int) -> bool:
        return (tick - origen) * TICKS_POR_NEGRA % por_negra == 0

    puestas: dict[tuple[int, int], Nota] = {}
    sin_final: set[tuple[int, int]] = set()
    ajustadas: set[tuple[int, int]] = set()
    for leida in melodicas:
        tick = situar(leida.inicio)
        sitio = (tick, leida.midi)
        tiene_final = leida.fin is not None and leida.fin > leida.inicio
        duracion = max(1, situar(leida.fin) - tick) if tiene_final else TICKS_POR_NEGRA
        # De las que coinciden queda la más larga.
        if sitio in puestas and puestas[sitio].duracion >= duracion:
            continue
        puestas[sitio] = Nota(tick=tick, duracion=duracion, midi=leida.midi)
        exacta = es_exacto(leida.inicio) and (not tiene_final or es_exacto(leida.fin))
        for conjunto, dentro in ((sin_final, not tiene_final), (ajustadas, not exacta)):
            (conjunto.add if dentro else conjunto.discard)(sitio)
    return NotasMidi(
        notas=[puestas[sitio] for sitio in sorted(puestas)],
        percusion=percusion,
        repetidas=len(melodicas) - len(puestas),
        sin_final=len(sin_final),
        ajustadas=len(ajustadas),
    )
