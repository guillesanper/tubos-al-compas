"""Modelos Pydantic de los contratos."""

from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class Contrato(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class ErrorApi(Contrato):
    codigo: str
    mensaje: str
    solucion: str


class EstadoAplicacion(Contrato):
    version: str
    sistema: str


class EstadoTrabajo(StrEnum):
    PENDIENTE = "pendiente"
    EN_CURSO = "en_curso"
    COMPLETADO = "completado"
    CANCELADO = "cancelado"
    ERROR = "error"


class TrabajoIniciado(Contrato):
    job_id: str


class Trabajo(Contrato):
    job_id: str
    tipo: str
    estado: EstadoTrabajo
    progreso: float = Field(ge=0, le=1)
    mensaje: str
    resultado: Any
    error: ErrorApi | None


class ProgramaExterno(Contrato):
    nombre: str
    version: str


class ResultadoComprobacion(Contrato):
    programas: list[ProgramaExterno]


class RecepcionVideo(Contrato):
    """Dónde envía la interfaz un vídeo, por trozos."""

    # Para pedir después al backend que use el vídeo recibido.
    id: str
    # Dirección completa: PUT añade un trozo y DELETE descarta lo recibido.
    direccion: str


class CodificacionIniciada(Contrato):
    """Trabajo que crea un vídeo con FFmpeg. Su resultado es un `VideoRecibido`."""

    job_id: str
    # Dirección completa: PUT envía un fotograma en YUV 4:2:0, entero y en orden.
    direccion: str


class VideoRecibido(Contrato):
    """Un vídeo sin audio que espera en el backend, igual que si lo enviara la interfaz."""

    id: str
    direccion: str
    tamano: int


class Destino(Contrato):
    """Dónde ha elegido el usuario que se guarde un vídeo o un audio."""

    id: str
    # Solo para mostrarla.
    ruta: str


class EleccionDestino(Contrato):
    # Nulo si el usuario cierra el diálogo sin elegir.
    destino: Destino | None


class VideoGuardado(Contrato):
    ruta: str
    tamano: int


class AudioGuardado(Contrato):
    ruta: str
    tamano: int


class CancionElegida(Contrato):
    id: str
    # Los dos son solo para mostrarlos. El nombre va sin extensión.
    nombre: str
    archivo: str


class EleccionCancion(Contrato):
    # Nulo si el usuario cierra el diálogo sin elegir.
    cancion: CancionElegida | None


class ImportacionIniciada(Contrato):
    # Nulo si el usuario cierra el diálogo sin elegir.
    job_id: str | None


class AudioImportado(Contrato):
    """Una canción del usuario, ya decodificada al WAV canónico."""

    nombre: str
    # Dirección completa en el servidor local, válida hasta cerrar la aplicación.
    audio: str
    duracion: float = Field(gt=0, allow_inf_nan=False)
    # Del archivo original, no del WAV. Identifica su contenido.
    sha256: str


class VarianteTransporte(StrEnum):
    """Motor de Rubber Band."""

    R2 = "r2"
    R3 = "r3"
    R3_FORMANTES = "r3_formantes"


class AudioTransportado(Contrato):
    """Una canción importada en otro tono, como WAV del mismo formato que el canónico."""

    # Con 0 semitonos es la de la canción importada: no se crea otro archivo.
    audio: str
    duracion: float = Field(gt=0, allow_inf_nan=False)
    semitonos: int
    variante: VarianteTransporte


class AudioLento(AudioTransportado):
    """Una canción más despacio, para sacar las notas. Dura más, y no va en el vídeo."""

    velocidad: int
    """En tanto por ciento de la original."""
