"""Los ocho tubos diatónicos, de Do4 a Do5."""

from tubos.contratos import Tubo

MIDI_DO4 = 60

# Colores de partida, sin confirmar con el fabricante.
_DIATONICOS = (
    (60, "Do", "#e53935"),
    (62, "Re", "#fb8c00"),
    (64, "Mi", "#fdd835"),
    (65, "Fa", "#9ccc65"),
    (67, "Sol", "#1b7f3b"),
    (69, "La", "#7e57c2"),
    (71, "Si", "#f06292"),
    (72, "Do'", "#e53935"),
)


def longitud_relativa(midi: int) -> float:
    """Longitud respecto al tubo de Do4: una octava más aguda mide la mitad.

    Es la proporción de un tubo ideal, sin la corrección de los extremos.
    """
    return 2 ** ((MIDI_DO4 - midi) / 12)


def tubos_diatonicos() -> list[Tubo]:
    """Tubos con los nombres y colores de partida, de grave a agudo."""
    return [
        Tubo(midi=midi, nombre=nombre, color=color, longitud=longitud_relativa(midi))
        for midi, nombre, color in _DIATONICOS
    ]
