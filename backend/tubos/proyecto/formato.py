"""Lo que se escribe de un proyecto, además de su canción y su imagen de fondo.

Si un cambio hace que una versión anterior de la aplicación no pueda leerlo bien, hay que
aumentar `VERSION`: así esa versión dice que el proyecto es más nuevo, y no que está dañado.
"""

import json
import re
from pathlib import PurePosixPath
from typing import Any, Literal

from pydantic import Field, ValidationError

from tubos.contratos import AudioImportado, ContenidoProyecto
from tubos.contratos.modelos import Contrato
from tubos.errores import ErrorTubos

FORMATO = "tubos-al-compas"
VERSION = 3
"""La 2 añade qué tubos hay y la 3, la imagen de fondo. Las anteriores se siguen abriendo."""


class NoEsProyecto(Exception):
    """El archivo es de otra cosa."""


class ProyectoDanado(Exception):
    """Es un proyecto, pero no se puede leer. El texto dice por qué, en minúscula."""


class CancionGuardada(Contrato):
    nombre: str = Field(max_length=1000)
    archivo: str = Field(max_length=100)
    """Cómo se llama su copia, junto a estos datos."""
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


class DatosProyecto(Contrato):
    formato: Literal["tubos-al-compas"] = FORMATO
    version: Literal[1, 2, 3] = VERSION
    cancion: CancionGuardada
    contenido: ContenidoProyecto


def extension(nombre: str) -> str:
    """La de un archivo, si es normal. Lo demás no se puede usar en un nombre propio."""
    encontrada = PurePosixPath(nombre).suffix.lower()
    return encontrada if re.fullmatch(r"\.[a-z0-9]{1,5}", encontrada) else ""


def crear_datos(
    cancion: AudioImportado, archivo: str, contenido: ContenidoProyecto
) -> DatosProyecto:
    guardada = CancionGuardada(nombre=cancion.nombre, archivo=archivo, sha256=cancion.sha256)
    return DatosProyecto(cancion=guardada, contenido=contenido)


def leer_datos(texto: bytes) -> DatosProyecto:
    """El texto puede venir de cualquier sitio: no se da nada por bueno."""
    try:
        datos = json.loads(texto)
    except (ValueError, RecursionError) as fallo:
        raise ProyectoDanado("sus datos no se entienden") from fallo
    return validar_datos(datos)


def validar_datos(datos: Any) -> DatosProyecto:
    if not isinstance(datos, dict) or datos.get("formato") != FORMATO:
        raise NoEsProyecto
    version = datos.get("version")
    if isinstance(version, int) and version > VERSION:
        raise ErrorTubos(
            "proyecto_mas_nuevo",
            "Ese proyecto se guardó con una versión más nueva de Tubos al compás.",
            "Actualiza la aplicación en este equipo y vuelve a abrirlo.",
        )
    try:
        return DatosProyecto.model_validate(datos)
    except (ValidationError, RecursionError) as fallo:
        raise ProyectoDanado("le faltan datos o no son correctos") from fallo
