"""El archivo `.tubos`: un ZIP con los datos, la canción original y la imagen de fondo, si hay.

Al abrirlo no se confía en él. Solo se leen esos archivos, con un límite de tamaño que
se comprueba al descomprimir, y los nombres que lleva dentro nunca se usan para escribir.
"""

import hashlib
import lzma
import os
import struct
import zipfile
import zlib
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO

from tubos.contratos import AudioImportado, ContenidoProyecto, ProyectoGuardado
from tubos.errores import ErrorTubos
from tubos.exportacion.parcial import escribir_aparte
from tubos.imagen.preparacion import PREPARADA_MAXIMA
from tubos.proyecto.formato import (
    DatosProyecto,
    NoEsProyecto,
    ProyectoDanado,
    crear_datos,
    extension,
    leer_datos,
)
from tubos.trabajos.contexto import ContextoTrabajo

DATOS = "proyecto.json"
IMAGEN = "imagen.png"
DATOS_MAXIMOS = 20_000_000
CANCION_MAXIMA = 2**32
"""Bytes. Un WAV no puede ocupar más."""
_COPIAR_DE_UNA_VEZ = 1 << 20
_GUARDANDO = "Guardando el proyecto"
_ABRIENDO = "Abriendo el proyecto"
_COMPRESIONES = (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
_FALLOS_AL_LEER = (
    zipfile.BadZipFile,
    zlib.error,
    lzma.LZMAError,
    struct.error,
    EOFError,
    # Con contraseña o comprimido de una forma que no se conoce.
    RuntimeError,
    ValueError,
    OverflowError,
)


@dataclass(frozen=True)
class ProyectoLeido:
    datos: DatosProyecto
    original: Path
    """La canción, tal como la eligió el usuario."""
    imagen: Path | None
    """Sin comprobar. Es nula si no hay o si no se puede leer: sin ella, lo demás vale."""


def copiar_cancion(
    contexto: ContextoTrabajo,
    entrada: BinaryIO,
    salida: BinaryIO,
    sha256: str,
    total: int,
    mensaje: str,
) -> None:
    """La copia comprobando que es la que tiene que ser."""
    resumen = hashlib.sha256()
    copiado = 0
    while trozo := entrada.read(_COPIAR_DE_UNA_VEZ):
        copiado += len(trozo)
        if copiado > CANCION_MAXIMA:
            raise ProyectoDanado("su canción ocupa demasiado")
        resumen.update(trozo)
        salida.write(trozo)
        contexto.avanzar(copiado / max(1, total), mensaje)
    if resumen.hexdigest() != sha256:
        raise ProyectoDanado("su canción no es la que se guardó")


def escribir_proyecto(
    contexto: ContextoTrabajo,
    destino: Path,
    cancion: AudioImportado,
    original: Path,
    contenido: ContenidoProyecto,
    imagen: Path | None,
) -> ProyectoGuardado:
    """Hasta que no está entero no sustituye al que hubiera."""
    contexto.avanzar(0, _GUARDANDO)
    datos = crear_datos(cancion, f"cancion{extension(original.name)}", contenido)
    with escribir_aparte(destino) as parcial:
        try:
            total = original.stat().st_size
            if total > CANCION_MAXIMA:
                raise ErrorTubos(
                    "cancion_demasiado_grande",
                    "El archivo de la canción ocupa más de 4 GB y no cabe en un proyecto.",
                    "Conviértela con otro programa a MP3 o a FLAC y vuelve a elegirla.",
                )
            with parcial.open("xb") as archivo:
                with zipfile.ZipFile(archivo, "w") as paquete:
                    # Con la fecha fija, dos veces lo mismo da el mismo archivo.
                    ficha = zipfile.ZipInfo(DATOS)
                    ficha.compress_type = zipfile.ZIP_DEFLATED
                    paquete.writestr(ficha, datos.model_dump_json(indent=1))
                    # Ya viene comprimida: no se gasta tiempo en intentarlo otra vez.
                    ficha = zipfile.ZipInfo(datos.cancion.archivo)
                    ficha.file_size = total
                    with original.open("rb") as entrada, paquete.open(ficha, "w") as salida:
                        copiar_cancion(contexto, entrada, salida, cancion.sha256, total, _GUARDANDO)
                    if imagen:
                        paquete.writestr(zipfile.ZipInfo(IMAGEN), imagen.read_bytes())
                # Si se va la luz justo después, el archivo ya está en el disco.
                archivo.flush()
                os.fsync(archivo.fileno())
            tamano = parcial.stat().st_size
        except (OSError, ProyectoDanado) as fallo:
            raise ErrorTubos(
                "proyecto_no_guardado",
                "No se ha podido guardar el proyecto. Si ya había uno, sigue como estaba.",
                "Comprueba que la carpeta sigue disponible y que queda espacio en el disco, o "
                "guárdalo en otra.",
            ) from fallo
    return ProyectoGuardado(ruta=str(destino), tamano=tamano)


def _leer_con_limite(paquete: zipfile.ZipFile, nombre: str, limite: int) -> bytes:
    with paquete.open(_buscar(paquete, nombre)) as archivo:
        # El tamaño que declara el ZIP puede ser mentira: se cuenta lo que sale.
        datos = archivo.read(limite + 1)
    if len(datos) > limite:
        raise ProyectoDanado("sus datos ocupan demasiado")
    return datos


def _buscar(paquete: zipfile.ZipFile, nombre: str) -> zipfile.ZipInfo:
    ficha = paquete.getinfo(nombre)
    if ficha.compress_type not in _COMPRESIONES:
        raise ProyectoDanado("está comprimido de una forma desconocida")
    return ficha


def _extraer_imagen(paquete: zipfile.ZipFile, destino: Path) -> Path | None:
    try:
        destino.write_bytes(_leer_con_limite(paquete, IMAGEN, PREPARADA_MAXIMA))
    except (KeyError, ProyectoDanado, *_FALLOS_AL_LEER):
        return None
    return destino


def _extraer(contexto: ContextoTrabajo, origen: Path) -> ProyectoLeido:
    with zipfile.ZipFile(origen) as paquete:
        try:
            texto = _leer_con_limite(paquete, DATOS, DATOS_MAXIMOS)
        except KeyError:
            raise NoEsProyecto from None
        datos = leer_datos(texto)
        try:
            ficha = _buscar(paquete, datos.cancion.archivo)
        except KeyError:
            raise ProyectoDanado("le falta la canción") from None
        original = contexto.carpeta / f"original{extension(datos.cancion.archivo)}"
        with paquete.open(ficha) as entrada, original.open("xb") as salida:
            copiar_cancion(
                contexto, entrada, salida, datos.cancion.sha256, ficha.file_size, _ABRIENDO
            )
        imagen = datos.contenido.imagen and _extraer_imagen(
            paquete, contexto.carpeta / "imagen-guardada.png"
        )
    return ProyectoLeido(datos, original, imagen)


def _parece_zip(ruta: Path) -> bool:
    with ruta.open("rb") as archivo:
        return archivo.read(2) == b"PK"


def leer_proyecto(contexto: ContextoTrabajo, origen: Path) -> ProyectoLeido:
    """La canción y la imagen quedan extraídas en la carpeta del trabajo."""
    contexto.avanzar(0, _ABRIENDO)
    try:
        try:
            return _extraer(contexto, origen)
        except zipfile.BadZipFile as fallo:
            if not _parece_zip(origen):
                raise NoEsProyecto from fallo
            raise ProyectoDanado("está incompleto") from fallo
        except _FALLOS_AL_LEER as fallo:
            raise ProyectoDanado("no se puede leer su contenido") from fallo
    except NoEsProyecto as fallo:
        raise ErrorTubos(
            "no_es_un_proyecto",
            f"«{origen.name}» no es un proyecto de Tubos al compás.",
            "Elige un archivo .tubos. Para abrir una canción, usa «Elegir canción».",
        ) from fallo
    except ProyectoDanado as fallo:
        raise proyecto_danado(origen.name, str(fallo)) from fallo
    except OSError as fallo:
        raise ErrorTubos(
            "proyecto_sin_acceso",
            f"No se puede abrir «{origen.name}».",
            "Comprueba que sigue en su sitio, que no lo tiene abierto otro programa y que "
            "queda espacio en el disco.",
        ) from fallo


def proyecto_danado(nombre: str, motivo: str) -> ErrorTubos:
    return ErrorTubos(
        "proyecto_danado",
        f"«{nombre}» está dañado: {motivo}.",
        "Abre otra copia, si la tienes. Este archivo no se ha modificado.",
    )
