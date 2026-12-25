"""Contratos de los proyectos que se guardan y se abren."""

from enum import StrEnum

from pydantic import Field

from tubos.contratos.escena import DIATONICOS, Instrumento, NotaMidi, Partitura, Proyecto
from tubos.contratos.modelos import AudioTransportado, Contrato, Destino, VarianteTransporte


class TonoProyecto(Contrato):
    """Cómo está transportada la canción."""

    semitonos: int = Field(ge=-12, le=12)
    variante: VarianteTransporte
    # Falso si al guardar se estaba oyendo la original.
    se_oye: bool


class TuboProyecto(Contrato):
    """Lo que se ha cambiado de un tubo. Es nulo lo que sigue como al principio."""

    midi: NotaMidi
    nombre: str | None = Field(max_length=100)
    color: str | None = Field(pattern=r"^#[0-9a-f]{6}$")


class FondoVideo(StrEnum):
    OSCURO = "oscuro"
    BLANCO = "blanco"


class AjustesProyecto(Contrato):
    anticipacion: float = Field(ge=1, le=5)
    fondo: FondoVideo


class ContenidoProyecto(Contrato):
    """Todo lo que elige el usuario, aparte de la canción. Es lo que se guarda."""

    titulo: str = Field(max_length=1000)
    partitura: Partitura
    # Nulo si no está transportada.
    tono: TonoProyecto | None
    # Los nombres y colores que se han cambiado.
    tubos: list[TuboProyecto] = Field(max_length=128)
    # Los de la versión 1 del formato tienen siempre los ocho de partida.
    instrumento: Instrumento = Instrumento(tubos=list(DIATONICOS))
    ajustes: AjustesProyecto


class ProyectoAbierto(Contrato):
    """Un proyecto guardado, o una copia recuperada, con su canción lista para oírse."""

    proyecto: Proyecto
    contenido: ContenidoProyecto
    transporte: AudioTransportado | None
    # Dónde está guardado. Nulo en una copia de algo que no llegó a guardarse.
    archivo: Destino | None


class ProyectoGuardado(Contrato):
    ruta: str
    tamano: int


class CopiaEncontrada(Contrato):
    """Trabajo sin guardar de una vez que la aplicación se cerró mal."""

    titulo: str
    # La del proyecto al que pertenecía, si estaba guardado.
    ruta: str | None
    # En segundos desde 1970.
    fecha: float


class BusquedaCopia(Contrato):
    copia: CopiaEncontrada | None


class Hecho(Contrato):
    """Respuesta de lo que no tiene nada que devolver."""
