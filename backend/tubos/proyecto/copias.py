"""Copia automática del trabajo sin guardar.

Cada ventana tiene su carpeta, con la canción original y los datos. La canción se escribe una
vez y los datos, con cada cambio: así es rápido aunque la canción ocupe mucho. Al guardar el
proyecto o cerrar bien se borra. Si queda una, es que la aplicación se cerró mal.
"""

import contextlib
import json
import logging
import os
import shutil
import threading
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO

from tubos.contratos import AudioImportado, ContenidoProyecto
from tubos.errores import ErrorTubos
from tubos.proyecto.cerrojo import reservar
from tubos.proyecto.formato import (
    DatosProyecto,
    NoEsProyecto,
    ProyectoDanado,
    crear_datos,
    extension,
    validar_datos,
)

registro = logging.getLogger(__name__)
_DATOS = "copia.json"
_PARCIAL = ".parcial"


@dataclass(frozen=True)
class Abandonada:
    datos: DatosProyecto
    cancion: Path
    archivo: Path | None
    """El proyecto al que pertenecía, si estaba guardado."""
    fecha: float
    """Cuándo se hizo, en segundos desde 1970."""


@dataclass
class _Reservada:
    ruta: Path
    marca: BinaryIO

    def liberar(self) -> None:
        self.marca.close()

    def borrar(self) -> None:
        # Sin los datos ya no es una copia, aunque Windows no deje borrar lo demás.
        with contextlib.suppress(OSError):
            (self.ruta / _DATOS).unlink(missing_ok=True)
        self.liberar()
        shutil.rmtree(self.ruta, ignore_errors=True)


class Copias:
    def __init__(self, carpeta: Path) -> None:
        self._carpeta = carpeta
        self._propia: _Reservada | None = None
        self._encontrada: tuple[_Reservada, Abandonada] | None = None
        self._cerrojo = threading.RLock()

    def guardar(
        self,
        cancion: AudioImportado,
        original: Path,
        contenido: ContenidoProyecto,
        archivo: Path | None,
    ) -> None:
        """Sustituye la copia de esta ventana. Si se corta a la mitad, vale la anterior."""
        with self._cerrojo:
            try:
                carpeta = self._abrir_propia()
                copiada = carpeta / f"{cancion.sha256}{extension(original.name)}"
                if not copiada.is_file():
                    parcial = copiada.with_name(copiada.name + _PARCIAL)
                    shutil.copyfile(original, parcial)
                    parcial.replace(copiada)
                datos = crear_datos(cancion, copiada.name, contenido)
                self._escribir(
                    carpeta / _DATOS,
                    {
                        "archivo": str(archivo) if archivo else None,
                        "datos": datos.model_dump(mode="json"),
                    },
                )
                self._quitar_otras(carpeta, copiada)
            except OSError as fallo:
                raise ErrorTubos(
                    "copia_no_guardada",
                    "No se ha podido hacer la copia automática.",
                    "Guarda el proyecto y comprueba que queda espacio en el disco.",
                ) from fallo

    def _abrir_propia(self) -> Path:
        if self._propia is None:
            ruta = self._carpeta / f"copia-{uuid.uuid4().hex}"
            ruta.mkdir(parents=True)
            marca = reservar(ruta)
            if marca is None:
                raise OSError(f"No se puede escribir en {ruta}")
            self._propia = _Reservada(ruta, marca)
        return self._propia.ruta

    @staticmethod
    def _escribir(destino: Path, contenido: dict) -> None:
        parcial = destino.with_name(destino.name + _PARCIAL)
        with parcial.open("w", encoding="utf-8") as archivo:
            json.dump(contenido, archivo, ensure_ascii=False)
            archivo.flush()
            os.fsync(archivo.fileno())
        parcial.replace(destino)

    @staticmethod
    def _quitar_otras(carpeta: Path, actual: Path) -> None:
        """Las canciones de lo que se abrió antes."""
        for ruta in carpeta.iterdir():
            if ruta.name not in (actual.name, _DATOS) and ruta.stem != "en_uso":
                with contextlib.suppress(OSError):
                    ruta.unlink()

    def borrar(self) -> None:
        """La de esta ventana: ya no hay nada sin guardar."""
        with self._cerrojo:
            if self._propia:
                self._propia.borrar()
                self._propia = None

    def buscar(self) -> Abandonada | None:
        """La más reciente que dejó otra ventana que ya no está. Queda reservada para esta."""
        with self._cerrojo:
            if self._encontrada is None:
                self._encontrada = self._reservar_abandonada()
            return self._encontrada[1] if self._encontrada else None

    def descartar(self) -> None:
        """Borra la que se ha encontrado."""
        with self._cerrojo:
            if self._encontrada:
                self._encontrada[0].borrar()
                self._encontrada = None

    def cerrar(self) -> None:
        """Lo que no se haya borrado se ofrecerá la próxima vez."""
        with self._cerrojo:
            for reservada in (self._propia, self._encontrada and self._encontrada[0]):
                if reservada:
                    reservada.liberar()
            self._propia = self._encontrada = None

    def _reservar_abandonada(self) -> tuple[_Reservada, Abandonada] | None:
        mejor = None
        for ruta in self._carpeta.glob("copia-*"):
            marca = reservar(ruta)
            if marca is None:
                continue
            reservada = _Reservada(ruta, marca)
            if not (ruta / _DATOS).is_file():
                # Se cortó antes de terminar la primera.
                reservada.borrar()
                continue
            abandonada = self._leer(ruta)
            if abandonada is None or (mejor and mejor[1].fecha >= abandonada.fecha):
                reservada.liberar()
                continue
            if mejor:
                mejor[0].liberar()
            mejor = reservada, abandonada
        return mejor

    @staticmethod
    def _leer(ruta: Path) -> Abandonada | None:
        try:
            contenido = json.loads((ruta / _DATOS).read_bytes())
            datos = validar_datos(contenido["datos"])
            archivo = contenido["archivo"]
            return Abandonada(
                datos,
                # Solo el nombre: nunca se sale de la carpeta.
                ruta / Path(datos.cancion.archivo).name,
                Path(archivo) if archivo else None,
                (ruta / _DATOS).stat().st_mtime,
            )
        except (OSError, ValueError, KeyError, TypeError, NoEsProyecto, ProyectoDanado) as fallo:
            registro.warning("No se puede leer la copia %s: %r", ruta, fallo)
        except ErrorTubos as fallo:
            # De una versión más nueva: se conserva para ella.
            registro.warning("No se puede leer la copia %s: %s", ruta, fallo)
        return None
