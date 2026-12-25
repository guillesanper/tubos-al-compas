"""Las imágenes de fondo preparadas durante la sesión.

La interfaz solo recibe su dirección y su identificador, que es el resumen de su contenido:
no puede pedir otro archivo. Se conservan hasta cerrar, porque puede estar usándolas una
exportación o un guardado. Cada una ocupa unos pocos megas.
"""

import hashlib
import shutil
import threading
from pathlib import Path

from tubos.contratos import ImagenFondo, ImagenProyecto
from tubos.errores import ErrorTubos
from tubos.imagen.preparacion import (
    PREPARADA_MAXIMA,
    ImagenNoValida,
    comprobar_preparada,
    preparar_imagen,
)
from tubos.servidor import Medios
from tubos.trabajos.contexto import ContextoTrabajo


class AlmacenImagenes:
    def __init__(self, medios: Medios) -> None:
        self._medios = medios
        self._direcciones: dict[str, str] = {}
        self._cerrojo = threading.Lock()

    def preparar(self, contexto: ContextoTrabajo, origen: Path) -> ImagenFondo:
        """Una imagen que acaba de elegir el usuario."""
        preparada = preparar_imagen(contexto, origen)
        identificador = hashlib.sha256(preparada.ruta.read_bytes()).hexdigest()
        return self._publicar(preparada.ruta, identificador, origen.name, preparada.animada)

    def recuperar(
        self, contexto: ContextoTrabajo, ruta: Path, ficha: ImagenProyecto
    ) -> ImagenFondo:
        """La de un proyecto o una copia. Da `ImagenNoValida` si no es la que se guardó."""
        propia = contexto.carpeta / "imagen-recuperada.png"
        try:
            if ruta.stat().st_size > PREPARADA_MAXIMA:
                raise ImagenNoValida
            shutil.copyfile(ruta, propia)
            if hashlib.sha256(propia.read_bytes()).hexdigest() != ficha.id:
                raise ImagenNoValida
        except OSError as fallo:
            raise ImagenNoValida from fallo
        comprobar_preparada(propia)
        return self._publicar(propia, ficha.id, ficha.nombre)

    def buscar(self, ficha: ImagenProyecto | None) -> Path | None:
        """El archivo de una imagen ya preparada, para guardarlo."""
        if ficha is None:
            return None
        with self._cerrojo:
            direccion = self._direcciones.get(ficha.id)
        ruta = direccion and self._medios.buscar(direccion)
        if not ruta or not ruta.is_file():
            raise ErrorTubos(
                "imagen_no_disponible",
                "La imagen de fondo ya no está disponible.",
                "Vuelve a elegirla o quítala.",
            )
        return ruta

    def _publicar(
        self, ruta: Path, identificador: str, nombre: str, animada: bool = False
    ) -> ImagenFondo:
        with self._cerrojo:
            direccion = self._direcciones.get(identificador)
            if direccion is None:
                direccion = self._medios.publicar(ruta)
                self._direcciones[identificador] = direccion
        return ImagenFondo(id=identificador, nombre=nombre, direccion=direccion, animada=animada)
