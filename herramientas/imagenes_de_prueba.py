"""Imágenes de fondo inventadas, para no subir fotos de nadie.

    uv run python herramientas/imagenes_de_prueba.py carpeta

Cada una es un caso difícil para leer lo que va encima. Son siempre las mismas.
"""

import argparse
from pathlib import Path

import numpy as np
from PIL import Image

NOMBRES = ("clara", "oscura", "detalle", "blanca", "negra")


def _manchas(azar: np.random.Generator, ancho: int, alto: int, tamano: int) -> np.ndarray:
    """Luz suave que cambia de un sitio a otro, de 0 a 1."""
    pocas = azar.random((alto // tamano + 2, ancho // tamano + 2), np.float32)
    imagen = Image.fromarray((pocas * 255).astype(np.uint8))
    grande = imagen.resize((ancho, alto), Image.Resampling.BICUBIC)
    return np.asarray(grande, np.float32) / 255


def crear_imagen(nombre: str, ancho: int = 1920, alto: int = 1080) -> Image.Image:
    azar = np.random.default_rng(NOMBRES.index(nombre))
    if nombre in ("blanca", "negra"):
        return Image.new("RGB", (ancho, alto), "white" if nombre == "blanca" else "black")
    formas = sum(_manchas(azar, ancho, alto, t) / 2 ** (i + 1) for i, t in enumerate((240, 60, 12)))
    color = np.stack([_manchas(azar, ancho, alto, 300) for _ in range(3)], axis=2)
    grano = azar.normal(0, 0.015, (alto, ancho, 1)).astype(np.float32)
    if nombre == "clara":  # Como una playa a mediodía.
        luz = 0.72 + 0.25 * formas[:, :, None] + 0.12 * (color - 0.5)
    elif nombre == "oscura":  # Como un concierto, con unos focos.
        focos = np.clip(_manchas(azar, ancho, alto, 130) - 0.86, 0, 1) * 6
        luz = 0.16 * formas[:, :, None] * (0.5 + color) + focos[:, :, None] * (0.4 + 0.6 * color)
    else:  # Como un público o un bosque: del negro al blanco en pocos píxeles.
        luz = _manchas(azar, ancho, alto, 5)[:, :, None] * 0.9 + 0.5 * color - 0.2
        luz = np.where(_manchas(azar, ancho, alto, 26)[:, :, None] > 0.5, luz, 1 - luz)
    return Image.fromarray((np.clip(luz + grano, 0, 1) * 255).astype(np.uint8))


def principal() -> None:
    opciones = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    opciones.add_argument("carpeta", type=Path)
    carpeta = opciones.parse_args().carpeta
    carpeta.mkdir(parents=True, exist_ok=True)
    for nombre in NOMBRES:
        crear_imagen(nombre).save(carpeta / f"{nombre}.jpg", quality=92)


if __name__ == "__main__":
    principal()
