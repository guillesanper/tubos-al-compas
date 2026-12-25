"""De la foto del usuario a la imagen que se dibuja.

El archivo no es de fiar: qué es se mira en su contenido, y lo que ocupa, antes de
decodificarlo. Lo que sale es siempre un PNG en sRGB que cabe en un vídeo de 1080p, sin girar y
sin los datos de la foto, como el lugar en el que se hizo. El original solo se lee.
"""

import io
import logging
import struct
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image, ImageCms, ImageOps

from tubos.errores import ErrorTubos
from tubos.trabajos.contexto import ContextoTrabajo

registro = logging.getLogger(__name__)

ANCHO, ALTO = 1920, 1080
"""Lo que mide el vídeo más grande. No hace falta más detalle."""
BYTES_MAXIMOS = 100_000_000
PIXELES_MAXIMOS = 60_000_000
"""Las fotos de los móviles suelen tener 12, 48 o 50 millones."""
PREPARADA_MAXIMA = 20_000_000
"""Bytes de la ya preparada. Sin comprimir no llega a 9 MB."""

_MENSAJE = "Preparando la imagen"
_FORMATOS = ("PNG", "JPEG", "WEBP")
_GIRADAS = (5, 6, 7, 8)
"""Orientaciones de EXIF en las que el ancho y el alto están cambiados."""

# El límite es el propio, que se comprueba antes de decodificar y se explica mejor.
Image.MAX_IMAGE_PIXELS = None


class ImagenNoValida(Exception):
    """No es una imagen preparada, o está dañada."""


@dataclass(frozen=True)
class Preparada:
    ruta: Path
    animada: bool
    """Si el original se movía. Solo se usa su primer fotograma."""


def preparar_imagen(contexto: ContextoTrabajo, origen: Path) -> Preparada:
    contexto.avanzar(0, _MENSAJE)
    contenido = _leer(origen)
    formato = _reconocer(contenido)
    if formato is None:
        raise ErrorTubos(
            "imagen_no_reconocida",
            f"«{origen.name}» no es una imagen PNG, JPG o WebP.",
            "Elige otra, o ábrela con Paint o Fotos y guárdala como JPG o PNG.",
        )
    try:
        if formato == "WEBP":
            # Al abrirlo ya se reserva sitio para todos sus píxeles.
            _comprobar_pixeles(origen.name, *_medidas_de_webp(contenido))
        imagen = Image.open(io.BytesIO(contenido), formats=[formato])
        _comprobar_pixeles(origen.name, *imagen.size)
        contexto.avanzar(0.2, _MENSAJE)
        # Un JPG con varias fotos dentro, como los de algunos móviles, no está animado.
        animada = formato != "JPEG" and getattr(imagen, "n_frames", 1) > 1
        reducida = _reducir(imagen)
        contexto.avanzar(0.7, _MENSAJE)
        final = _a_srgb(_enderezar(reducida))
    except ErrorTubos:
        raise
    except MemoryError as fallo:
        raise ErrorTubos(
            "imagen_sin_memoria",
            f"No queda memoria para abrir «{origen.name}».",
            "Cierra otros programas, o guarda antes la imagen más pequeña.",
        ) from fallo
    except _FALLOS_AL_DECODIFICAR as fallo:
        registro.info("No se puede leer la imagen: %r", fallo)
        raise ErrorTubos(
            "imagen_danada",
            f"«{origen.name}» está dañada o incompleta.",
            "Consigue otra copia. Si se ve bien en otro programa, guárdala con él como PNG y "
            "elige ese archivo.",
        ) from fallo
    destino = contexto.carpeta / "imagen.png"
    try:
        final.save(destino, "PNG")
    except OSError as fallo:
        raise ErrorTubos(
            "imagen_no_guardada",
            "No se ha podido preparar la imagen.",
            "Comprueba que queda espacio en el disco.",
        ) from fallo
    contexto.avanzar(1, _MENSAJE)
    return Preparada(destino, animada)


def comprobar_preparada(ruta: Path) -> None:
    """La que viene en un proyecto puede haberla cambiado cualquiera."""
    try:
        with Image.open(ruta, formats=["PNG"]) as imagen:
            ancho, alto = imagen.size
            if ancho > ANCHO or alto > ALTO or imagen.mode not in ("RGB", "RGBA"):
                raise ImagenNoValida
            imagen.load()
    except _FALLOS_AL_DECODIFICAR as fallo:
        raise ImagenNoValida from fallo


# Con un archivo estropeado a propósito, Pillow falla de muchas maneras.
_FALLOS_AL_DECODIFICAR = (
    OSError,
    SyntaxError,
    ValueError,
    TypeError,
    LookupError,
    ArithmeticError,
    EOFError,
    AttributeError,
    RuntimeError,
    struct.error,
)


def _leer(origen: Path) -> bytes:
    try:
        with origen.open("rb") as archivo:
            contenido = archivo.read(BYTES_MAXIMOS + 1)
    except OSError as fallo:
        raise ErrorTubos(
            "imagen_sin_acceso",
            f"No se puede abrir «{origen.name}».",
            "Comprueba que sigue en su sitio y que no la tiene abierta otro programa.",
        ) from fallo
    if len(contenido) > BYTES_MAXIMOS:
        raise _demasiado_grande(origen.name, f"ocupa más de {BYTES_MAXIMOS // 1_000_000} MB")
    return contenido


def _reconocer(contenido: bytes) -> str | None:
    if contenido.startswith(b"\x89PNG\r\n\x1a\n"):
        return "PNG"
    if contenido.startswith(b"\xff\xd8\xff"):
        return "JPEG"
    if contenido[:4] == b"RIFF" and contenido[8:12] == b"WEBP":
        return "WEBP"
    return None


def _medidas_de_webp(contenido: bytes) -> tuple[int, int]:
    tipo = contenido[12:16]
    if tipo == b"VP8X":
        ancho, alto = (int.from_bytes(contenido[i : i + 3], "little") + 1 for i in (24, 27))
    elif tipo == b"VP8L":
        datos = int.from_bytes(contenido[21:25], "little")
        ancho, alto = (datos & 0x3FFF) + 1, (datos >> 14 & 0x3FFF) + 1
    else:
        ancho, alto = (valor & 0x3FFF for valor in struct.unpack_from("<HH", contenido, 26))
    return ancho, alto


def _comprobar_pixeles(nombre: str, ancho: int, alto: int) -> None:
    if ancho * alto > PIXELES_MAXIMOS:
        millones = PIXELES_MAXIMOS // 1_000_000
        raise _demasiado_grande(
            nombre, f"mide {ancho} × {alto} píxeles, y se admiten {millones} millones"
        )


def _demasiado_grande(nombre: str, motivo: str) -> ErrorTubos:
    return ErrorTubos(
        "imagen_demasiado_grande",
        f"«{nombre}» es demasiado grande: {motivo}.",
        "Redúcela con otro programa, como Paint o Fotos. Para el vídeo basta con "
        f"{ANCHO} × {ALTO}.",
    )


def _orientacion(imagen: Image.Image) -> int:
    try:
        return imagen.getexif().get(0x0112, 1)
    except _FALLOS_AL_DECODIFICAR:
        # Unos datos estropeados no impiden ver la foto.
        return 1


def _reducir(imagen: Image.Image) -> Image.Image:
    """El centro, con la forma del vídeo. Las pequeñas no se amplían aquí."""
    marco = (ALTO, ANCHO) if _orientacion(imagen) in _GIRADAS else (ANCHO, ALTO)
    if imagen.format in ("JPEG", "MPO"):
        # Un JPG se puede decodificar ya más pequeño: tarda y ocupa mucho menos.
        imagen.draft(None, marco)
    imagen.load()
    if imagen.mode.startswith("I;16"):
        # Al convertirla, Pillow dejaría en blanco casi todo.
        exif = imagen.info.get("exif")
        imagen = Image.fromarray((np.asarray(imagen) >> 8).astype(np.uint8))
        if exif:
            imagen.info["exif"] = exif
    elif imagen.mode not in ("RGB", "RGBA", "L", "LA", "CMYK"):
        con_alfa = imagen.mode in ("PA", "La", "RGBa") or "transparency" in imagen.info
        imagen = imagen.convert("RGBA" if con_alfa else "RGB")
    elif "transparency" in imagen.info:
        imagen = imagen.convert("RGBA")
    ancho, alto = imagen.size
    escala = max(marco[0] / ancho, marco[1] / alto)
    ancho_util, alto_util = min(ancho, marco[0] / escala), min(alto, marco[1] / escala)
    izquierda, arriba = (ancho - ancho_util) / 2, (alto - alto_util) / 2
    return imagen.resize(
        [max(1, round(lado * min(1, escala))) for lado in (ancho_util, alto_util)],
        Image.Resampling.LANCZOS,
        (izquierda, arriba, izquierda + ancho_util, arriba + alto_util),
    )


def _enderezar(imagen: Image.Image) -> Image.Image:
    """Como la enseñan los demás programas, según sus datos EXIF."""
    try:
        return ImageOps.exif_transpose(imagen)
    except _FALLOS_AL_DECODIFICAR:
        return imagen


def _a_srgb(imagen: Image.Image) -> Image.Image:
    """Los móviles guardan las fotos con más colores que una pantalla normal."""
    con_alfa = imagen.mode in ("LA", "RGBA")
    alfa = imagen.getchannel("A") if con_alfa else None
    if con_alfa:
        imagen = imagen.convert("L" if imagen.mode == "LA" else "RGB")
    perfil = imagen.info.get("icc_profile")
    if perfil:
        try:
            imagen = ImageCms.profileToProfile(
                imagen,
                ImageCms.ImageCmsProfile(io.BytesIO(perfil)),
                ImageCms.createProfile("sRGB"),
                outputMode="RGB",
            )
        except (ImageCms.PyCMSError, *_FALLOS_AL_DECODIFICAR):
            registro.info("La imagen tiene un perfil de color que no se entiende")
    imagen = imagen.convert("RGB")
    if alfa and alfa.getextrema()[0] < 255:
        imagen.putalpha(alfa)
    # Lo que quede aquí se escribiría en el PNG.
    imagen.info.clear()
    return imagen
