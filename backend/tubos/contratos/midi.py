"""Contratos de los archivos MIDI que se importan y se exportan."""

from pydantic import Field

from tubos.contratos.escena import Nota, NotaMidi
from tubos.contratos.modelos import Contrato


class PistaMidi(Contrato):
    """Algo que se puede elegir de un archivo: una pista entera o uno de sus canales."""

    nombre: str
    # De 1 a 16. Nulo si es la pista entera.
    canal: int | None
    # Las que se pueden importar, sin contar la percusión.
    notas: int
    percusion: int
    # Nulos si no hay notas que importar.
    grave: NotaMidi | None
    agudo: NotaMidi | None
    # Falso si tiene más notas de las que se admiten.
    cabe: bool


class MidiLeido(Contrato):
    """Un archivo ya leído, para elegir la pista."""

    id: str
    nombre: str
    pistas: list[PistaMidi] = Field(min_length=1)
    maximo: int
    """Las notas que se admiten de una vez."""
    tempos: int
    """Cuántos distintos tiene el archivo. No se usan: las notas van con el de la canción."""
    compases: list[str]
    """Los tipos de compás distintos que tiene, como «3/4»."""


class NotasMidi(Contrato):
    """Las notas de una pista y lo que ha habido que cambiar para poder escribirlas."""

    # Los ticks, desde el compás 1. La altura es la del archivo: es como tienen que sonar.
    notas: list[Nota]
    percusion: int
    """Golpes que se quedan fuera."""
    repetidas: int
    """Las que coincidían en sitio y altura con otra, que se quedan fuera."""
    sin_final: int
    """Las que no tenían final o no duraban nada: duran una negra."""
    ajustadas: int
    """Las que se han movido al tick más cercano, por la resolución del archivo."""


class MidiGuardado(Contrato):
    ruta: str
    notas: int
    fuera: int
    """Las que no caben en un archivo MIDI y no se han guardado."""
    compases_previos: int
    """Los que hay en el archivo antes del compás 1, para la anacrusa."""
