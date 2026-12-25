"""De las notas a un archivo MIDI.

Se escriben **tal como suenan**: es lo que se ve en el piano roll, y así otro programa puede
tocarlas encima de la canción que se está oyendo.

Un archivo MIDI empieza en el tick 0 y no admite nada antes. Si hay anacrusa se ponen delante
los compases enteros que hagan falta, y una marca dice dónde está el compás 1. Al ser enteros,
los demás programas dibujan cada nota en su pulso, y al importarlo la marca deshace el cambio.
"""

import io
from collections.abc import Sequence
from pathlib import Path

from mido import Message, MetaMessage, MidiFile, MidiTrack

from tubos.contratos import MidiGuardado, Nota, Partitura
from tubos.errores import ErrorTubos
from tubos.exportacion.parcial import escribir_aparte
from tubos.midi.textos import MARCA_COMPAS_1, codificar
from tubos.musica.ritmo import tipo_de_compas
from tubos.musica.tempo import TICKS_POR_NEGRA

PERCUSION = 9
"""El canal 10: en él, cada altura es un instrumento de percusión distinto."""
TICK_MAXIMO = 0x0FFFFFFF
"""Lo que cabe entre dos sucesos de un archivo MIDI."""
_CANALES = [canal for canal in range(16) if canal != PERCUSION]
_FUERZA = 96
_TEMPO_MAXIMO = 0xFFFFFF
_RELOJES_POR_NEGRA = 24


def guardar_midi(destino: Path, titulo: str, partitura: Partitura, semitonos: int) -> MidiGuardado:
    """Hasta que no está entero no sustituye al que hubiera."""
    archivo, escritas, previos = crear_midi(titulo, partitura, semitonos)
    # En memoria primero: ocupa poco, y si algo no se pudiera escribir no se toca el disco.
    contenido = io.BytesIO()
    archivo.save(file=contenido)
    with escribir_aparte(destino) as parcial:
        try:
            with parcial.open("xb") as salida:
                salida.write(contenido.getvalue())
        except OSError as fallo:
            raise ErrorTubos(
                "midi_no_guardado",
                "No se ha podido guardar el archivo MIDI. Si ya había uno, sigue como estaba.",
                "Comprueba que la carpeta sigue disponible y que queda espacio en el disco, o "
                "guárdalo en otra.",
            ) from fallo
    return MidiGuardado(
        ruta=str(destino),
        notas=escritas,
        fuera=len(partitura.notas) - escritas,
        compases_previos=previos,
    )


def crear_midi(titulo: str, partitura: Partitura, semitonos: int) -> tuple[MidiFile, int, int]:
    """El archivo, cuántas notas lleva y cuántos compases tiene antes del 1."""
    ritmo = partitura.ritmo
    if ritmo is None or not partitura.notas:
        raise ErrorTubos(
            "midi_sin_notas",
            "No hay notas que exportar.",
            "Marca el ritmo de la canción y escribe alguna nota.",
        )
    tipo = tipo_de_compas(ritmo)
    # Hacia arriba, y ninguno si no hay nada antes del compás 1.
    previos = max(0, -(min(nota.tick for nota in partitura.notas) // tipo.ticks))
    inicio = previos * tipo.ticks
    # MIDI guarda microsegundos enteros por negra: a 97,3, el error es de 0,2 ms en 4 minutos.
    tempo = round(60e6 / ritmo.negras_por_minuto)
    lejos = max(inicio + nota.tick + nota.duracion for nota in partitura.notas) > TICK_MAXIMO
    if tempo > _TEMPO_MAXIMO or lejos:
        raise ErrorTubos(
            "midi_imposible",
            "Hay notas demasiado lejos del compás 1, o el tempo es demasiado lento para un "
            "archivo MIDI.",
            "Revisa el tempo de la canción y borra las notas que estén muy lejos.",
        )
    direccion = MidiTrack(
        [
            MetaMessage("track_name", name=codificar(titulo)),
            MetaMessage(
                "time_signature",
                numerator=tipo.numerador,
                denominator=tipo.denominador,
                clocks_per_click=tipo.ticks_por_pulso * _RELOJES_POR_NEGRA // TICKS_POR_NEGRA,
            ),
            MetaMessage("set_tempo", tempo=tempo),
            MetaMessage("marker", text=codificar(MARCA_COMPAS_1), time=inicio),
        ]
    )
    repartidas = _repartir(partitura.notas, semitonos)
    melodia = MidiTrack([MetaMessage("track_name", name="Notas")])
    sucesos = []
    for nota, midi, canal in repartidas:
        sucesos.append((inicio + nota.tick, "note_on", midi, canal))
        sucesos.append((inicio + nota.tick + nota.duracion, "note_off", midi, canal))
    anterior = 0
    # Por orden alfabético, en el mismo tick se apaga una nota antes de encender la siguiente.
    for tick, clase, midi, canal in sorted(sucesos):
        melodia.append(
            Message(clase, note=midi, channel=canal, velocity=_FUERZA, time=tick - anterior)
        )
        anterior = tick
    archivo = MidiFile(type=1, ticks_per_beat=TICKS_POR_NEGRA, tracks=[direccion, melodia])
    return archivo, len(repartidas), previos


def _repartir(notas: Sequence[Nota], semitonos: int) -> list[tuple[Nota, int, int]]:
    """Cada nota con su altura y su canal. Las que no caben en el archivo no están.

    Casi todas van al primer canal. En uno no se puede distinguir de quién es cada final si se
    pisan dos notas de la misma altura, así que la segunda va a otro.
    """
    libres: dict[tuple[int, int], int] = {}
    repartidas = []
    for nota in sorted(notas, key=lambda nota: (nota.tick, nota.midi)):
        midi = nota.midi + semitonos
        if not 0 <= midi <= 127:
            continue
        for canal in _CANALES:
            if libres.get((midi, canal), nota.tick) <= nota.tick:
                libres[midi, canal] = nota.tick + nota.duracion
                repartidas.append((nota, midi, canal))
                break
    return repartidas
