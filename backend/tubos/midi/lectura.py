"""De un archivo MIDI a sus notas.

El archivo puede venir de cualquier sitio: se limita lo que ocupa y no se da nada por bueno.
"""

import io
import struct
from collections import defaultdict, deque
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path

from mido import MidiFile, MidiTrack
from mido.midifiles.meta import MetaSpec, add_meta_spec

from tubos.errores import ErrorTubos
from tubos.midi.escritura import PERCUSION, TICK_MAXIMO
from tubos.midi.textos import descodificar, es_marca_compas_1
from tubos.trabajos.contexto import ContextoTrabajo

TAMANO_MAXIMO = 1_000_000
"""Bytes. El de una canción entera no suele pasar de 200 000."""
_LEYENDO = "Leyendo el archivo MIDI"
_AVISAR_CADA = 1 << 14
_SEGUIDOS_MAXIMOS = 4096
_DENOMINADOR_MAXIMO = 64
_FALLOS_AL_LEER = (
    OSError,
    EOFError,
    ValueError,
    LookupError,
    TypeError,
    OverflowError,
    struct.error,
)


def _ignorar_metadatos() -> None:
    """Hace que mido no interprete los metadatos que aquí no se usan.

    Con los que no conoce pierde el tiempo que llevan, y las notas siguientes se adelantarían.
    Y rechaza el archivo entero por una armadura rara, que aquí da igual.
    """
    usados = {0x03, 0x06, 0x2F, 0x51, 0x58}
    for byte in set(range(0x80)) - usados:
        clase = type(
            f"Ignorado{byte}",
            (MetaSpec,),
            {
                "type": f"ignorado_{byte}",
                "type_byte": byte,
                "attributes": [],
                "defaults": [],
                "decode": lambda *_: None,
            },
        )
        add_meta_spec(clase)


_ignorar_metadatos()


@dataclass(slots=True)
class NotaLeida:
    """Con los ticks del archivo, desde su principio."""

    inicio: int
    midi: int
    canal: int
    fin: int | None = None


@dataclass(frozen=True)
class PistaLeida:
    nombre: str
    notas: list[NotaLeida]


@dataclass
class ArchivoLeido:
    nombre: str
    ticks_por_negra: int
    pistas: list[PistaLeida] = field(default_factory=list)
    compas_1: int | None = None
    """El tick de la marca que pone esta aplicación al exportar, si está."""
    tempos: set[int] = field(default_factory=set)
    compases: list[str] = field(default_factory=list)


class _Entrada(io.BytesIO):
    """Avisa del progreso, y así se puede cancelar aunque mido lea el archivo de una vez."""

    def __init__(self, datos: bytes, contexto: ContextoTrabajo) -> None:
        super().__init__(datos)
        self._total = len(datos)
        self._contexto = contexto
        self._siguiente = 0
        self._seguidos = 0

    def read(self, cuantos: int | None = -1) -> bytes:
        leido = super().read(cuantos)
        # mido no limita lo que ocupa un número, que sigue mientras los bytes sean altos. Con
        # uno de un megabyte estaría minutos.
        self._seguidos = self._seguidos + 1 if leido >= b"\x80" else 0
        if self._seguidos > _SEGUIDOS_MAXIMOS:
            raise ValueError("Un número no se acaba.")
        if self.tell() >= self._siguiente:
            self._siguiente = self.tell() + _AVISAR_CADA
            self._contexto.avanzar(self.tell() / self._total, _LEYENDO)
        return leido


def leer_midi(contexto: ContextoTrabajo, origen: Path) -> ArchivoLeido:
    contexto.avanzar(0, _LEYENDO)
    nombre = origen.name
    try:
        with origen.open("rb") as abierto:
            datos = abierto.read(TAMANO_MAXIMO + 1)
    except OSError as fallo:
        raise ErrorTubos(
            "midi_sin_acceso",
            f"No se puede abrir «{nombre}».",
            "Comprueba que sigue en su sitio y que no lo tiene abierto otro programa.",
        ) from fallo
    if not datos.startswith(b"MThd"):
        raise ErrorTubos(
            "no_es_midi",
            f"«{nombre}» no es un archivo MIDI.",
            "Elige un archivo .mid. Para abrir una canción, usa «Elegir otra canción».",
        )
    if len(datos) > TAMANO_MAXIMO:
        raise ErrorTubos(
            "midi_demasiado_grande",
            f"«{nombre}» ocupa más de 1 MB, que es lo que se admite.",
            "Ábrelo con otro programa y exporta solo la pista que necesitas.",
        )
    try:
        midi = MidiFile(file=_Entrada(datos, contexto))
        if midi.ticks_per_beat > 0:
            return _reunir(contexto, nombre, midi)
    except _FALLOS_AL_LEER as fallo:
        raise _danado(nombre) from fallo
    if midi.ticks_per_beat == 0:
        raise _danado(nombre)
    # Los negativos son fotogramas por segundo.
    raise ErrorTubos(
        "midi_sin_compases",
        f"«{nombre}» mide el tiempo en segundos y no en compases, y no se sabe dónde va cada nota.",
        "Expórtalo otra vez desde el programa con el que se hizo, con la resolución en partes "
        "por negra (PPQ).",
    )


def _danado(nombre: str) -> ErrorTubos:
    return ErrorTubos(
        "midi_danado",
        f"«{nombre}» está dañado o incompleto.",
        "Prueba con otra copia, o ábrelo con otro programa y expórtalo de nuevo. Tus notas "
        "siguen como estaban.",
    )


def _reunir(contexto: ContextoTrabajo, nombre: str, midi: MidiFile) -> ArchivoLeido:
    archivo = ArchivoLeido(nombre, midi.ticks_per_beat)
    for pista in midi.tracks:
        contexto.comprobar_cancelacion()
        archivo.pistas.append(_leer_pista(archivo, pista))
    return archivo


def _leer_pista(archivo: ArchivoLeido, pista: MidiTrack) -> PistaLeida:
    """Anota también en `archivo` los tempos, los compases y la marca que encuentre."""
    nombre = ""
    notas: list[NotaLeida] = []
    # Las que suenan, por canal y altura. Si se pisan dos, acaba antes la que empezó antes.
    abiertas: defaultdict[tuple[int, int], deque[NotaLeida]] = defaultdict(deque)
    tick = 0
    for mensaje in pista:
        if mensaje.time > TICK_MAXIMO:
            raise ValueError("Hay una espera imposible.")
        tick += mensaje.time
        match mensaje.type:
            case "note_on" if mensaje.velocity > 0:
                nota = NotaLeida(tick, mensaje.note, mensaje.channel)
                notas.append(nota)
                abiertas[mensaje.channel, mensaje.note].append(nota)
            case "note_on" | "note_off":
                if suenan := abiertas[mensaje.channel, mensaje.note]:
                    suenan.popleft().fin = tick
            case "track_name":
                nombre = nombre or descodificar(mensaje.name)
            case "marker":
                if archivo.compas_1 is None and es_marca_compas_1(mensaje.text):
                    archivo.compas_1 = tick
            case "set_tempo":
                archivo.tempos.add(mensaje.tempo)
            case "time_signature" if mensaje.denominator <= _DENOMINADOR_MAXIMO:
                _anotar(archivo.compases, f"{mensaje.numerator}/{mensaje.denominator}")
    return PistaLeida(nombre, notas)


def _anotar(lista: list[str], nuevo: str) -> None:
    if nuevo not in lista:
        lista.append(nuevo)


def separar_percusion(notas: Iterable[NotaLeida]) -> tuple[list[NotaLeida], int]:
    """Las notas con altura, y cuántos golpes de percusión había."""
    todas = list(notas)
    melodicas = [nota for nota in todas if nota.canal != PERCUSION]
    return melodicas, len(todas) - len(melodicas)
