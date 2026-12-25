"""Los tubos que se pueden usar, de Do3 a Do6, con su nombre y su color de partida."""

from collections.abc import Iterable

from tubos.contratos import Tubo
from tubos.contratos.escena import DIATONICOS

MIDI_DO4 = 60

# Colores de partida, sin confirmar con el fabricante. Cada nota tiene el mismo en todas las
# octavas. Los nombres llevan «#» y no «♯» porque la letra del vídeo no tiene ese signo.
_NOTAS = (
    ("Do", "#e53935"),
    ("Do#", "#b5452c"),
    ("Re", "#fb8c00"),
    ("Re#", "#c08a00"),
    ("Mi", "#fdd835"),
    ("Fa", "#9ccc65"),
    ("Fa#", "#43a047"),
    ("Sol", "#1b7f3b"),
    ("Sol#", "#1e88a8"),
    ("La", "#7e57c2"),
    ("La#", "#a63d9e"),
    ("Si", "#f06292"),
)


def longitud_relativa(midi: int) -> float:
    """Longitud respecto al tubo de Do4: una octava más aguda mide la mitad.

    Es la proporción de un tubo ideal, sin la corrección de los extremos.
    """
    return 2 ** ((MIDI_DO4 - midi) / 12)


def _nombrar(midi: int) -> str:
    """La octava central no lleva nada, las de encima llevan comillas y la de debajo, su número."""
    nombre, octava = _NOTAS[midi % 12][0], midi // 12 - 1
    return nombre + "'" * (octava - 4) if octava >= 4 else f"{nombre}{octava}"


def crear_tubos(alturas: Iterable[int]) -> list[Tubo]:
    """Tubos con los nombres y colores de partida, de grave a agudo."""
    return [
        Tubo(
            midi=midi,
            nombre=_nombrar(midi),
            color=_NOTAS[midi % 12][1],
            longitud=longitud_relativa(midi),
        )
        for midi in sorted(alturas)
    ]


def tubos_diatonicos() -> list[Tubo]:
    """Los ocho de partida, de Do4 a Do5."""
    return crear_tubos(DIATONICOS)
