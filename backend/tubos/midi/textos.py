"""Los textos de un archivo MIDI, que no dice con qué letras están escritos.

mido los da y los recibe en latin-1, donde cada byte es una letra. Aquí se escriben en UTF-8,
y se leen así si se puede.
"""

import contextlib
import unicodedata

MARCA_COMPAS_1 = "Compás 1"
"""Marca que dice dónde está el compás 1 si el archivo tiene antes una anacrusa."""
_LARGO_MAXIMO = 100


def codificar(texto: str) -> str:
    return texto.encode("utf-8", "replace").decode("latin-1")


def descodificar(texto: str) -> str:
    """Sin caracteres de control y sin pasarse de largo: es para enseñarlo."""
    with contextlib.suppress(UnicodeDecodeError):
        texto = texto.encode("latin-1").decode("utf-8")
    limpio = "".join(letra if letra.isprintable() else " " for letra in texto)
    return " ".join(limpio.split())[:_LARGO_MAXIMO]


def es_marca_compas_1(texto: str) -> bool:
    """Admite que otro programa le haya quitado la tilde o cambiado las mayúsculas."""

    def simple(palabras: str) -> str:
        partes = unicodedata.normalize("NFD", palabras)
        return "".join(letra for letra in partes if letra.isascii()).casefold()

    return simple(descodificar(texto)) == simple(MARCA_COMPAS_1)
