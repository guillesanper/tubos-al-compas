"""Canciones importadas y transportadas que se conservan durante la sesión.

Los archivos están en la carpeta de la sesión, que se borra al cerrar la aplicación. Si
entre todos pasan del límite, se borran los que hace más tiempo que no se usan.
"""

import hashlib
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from tubos.contratos import AudioImportado, AudioLento, AudioTransportado, VarianteTransporte
from tubos.errores import ErrorTubos
from tubos.servidor import Medios
from tubos.trabajos.contexto import ContextoTrabajo

LIMITE = 1_000_000_000
"""Bytes que pueden ocupar entre todos: unos 87 minutos de audio."""
_ESPERA = 0.1


@dataclass(frozen=True)
class Clave:
    """Dos peticiones con la misma clave dan el mismo resultado durante toda la sesión."""

    sha256: str
    """Del archivo original."""
    semitonos: int
    variante: VarianteTransporte
    velocidad: int = 100
    """En tanto por ciento."""


@dataclass
class _Guardado:
    datos: AudioImportado | AudioTransportado
    ruta: Path
    tamano: int
    usos: int = 0
    """Trabajos que lo están leyendo ahora."""
    resumen: str = ""
    original: Path | None = None
    """El archivo que eligió el usuario, copiado. Es el que se guarda en los proyectos."""


def _resumir(ruta: Path) -> str:
    with ruta.open("rb") as archivo:
        return hashlib.file_digest(archivo, "sha256").hexdigest()


class AlmacenAudio:
    def __init__(self, medios: Medios, limite: int = LIMITE) -> None:
        self._medios = medios
        self._limite = limite
        # Por dirección, en el orden en que se han usado: el primero es el más antiguo.
        self._guardados: dict[str, _Guardado] = {}
        self._transportes: dict[Clave, str] = {}
        self._en_curso: set[Clave] = set()
        self._cambio = threading.Condition()

    def guardar_cancion(
        self, cancion: AudioImportado, original: Path | None = None
    ) -> AudioImportado:
        """Se hace cargo de una canción recién importada y, si se da, de su original."""
        with self._cambio:
            self._guardar(cancion, original=original and self._medios.guardar(original))
        return cancion

    @contextmanager
    def usar_original(self, direccion: str) -> Iterator[tuple[AudioImportado, Path]]:
        """Como `usar_cancion`, con el archivo original en vez del decodificado.

        No cuenta como usarla: la copia automática de la canción anterior puede coincidir con la
        apertura de otra, y la que hay que conservar es la nueva.
        """
        with self.usar_cancion(direccion, marcar=False) as (cancion, _):
            original = self._guardados[direccion].original
            if original is None:
                raise ErrorTubos(
                    "original_no_disponible",
                    "No se conserva el archivo original de esa canción.",
                    "Vuelve a elegirlo.",
                )
            yield cancion, original

    @contextmanager
    def usar_cancion(
        self, direccion: str, marcar: bool = True
    ) -> Iterator[tuple[AudioImportado, Path]]:
        """Entrega una canción importada, que no se borra mientras se usa.

        No admite un resultado ya transportado: siempre se parte de la canción original.
        """
        with self.usar(direccion, marcar) as (datos, ruta):
            if not isinstance(datos, AudioImportado):
                raise ErrorTubos(
                    "audio_ya_transportado",
                    "Ese audio ya está transportado.",
                    "Vuelve a la canción original y elige el tono desde ella.",
                )
            yield datos, ruta

    @contextmanager
    def usar(
        self, direccion: str, marcar: bool = True
    ) -> Iterator[tuple[AudioImportado | AudioTransportado, Path]]:
        """Entrega un audio guardado, que no se borra mientras se usa.

        Con `marcar`, pasa a ser el último usado.
        """
        with self._cambio:
            guardado = self._guardados.get(direccion)
            if guardado is None or not guardado.ruta.is_file():
                raise ErrorTubos(
                    "audio_no_disponible",
                    "Esa canción ya no está disponible.",
                    "Vuelve a elegir el archivo original.",
                )
            if marcar:
                self._marcar_usado(direccion)
            guardado.usos += 1
        try:
            yield guardado.datos, guardado.ruta
        finally:
            with self._cambio:
                guardado.usos -= 1

    @contextmanager
    def reservar(self, contexto: ContextoTrabajo, clave: Clave) -> Iterator[None]:
        """Espera a que no haya otro trabajo creando lo mismo.

        Al entrar hay que mirar `buscar_transporte`: puede que el otro ya lo haya creado. Si
        se canceló o falló, le toca a quien esperaba.
        """
        with self._cambio:
            while clave in self._en_curso:
                self._cambio.wait(_ESPERA)
                contexto.comprobar_cancelacion()
            self._en_curso.add(clave)
        try:
            yield
        finally:
            with self._cambio:
                self._en_curso.discard(clave)
                self._cambio.notify_all()

    def buscar_transporte(self, clave: Clave) -> AudioTransportado | None:
        """Devuelve el resultado guardado si su archivo sigue como cuando se creó."""
        with self._cambio:
            direccion = self._transportes.get(clave)
            if direccion is None:
                return None
            resumen = self._guardados[direccion].resumen
        try:
            with self.usar(direccion) as (datos, ruta):
                if _resumir(ruta) == resumen:
                    return datos
        except (ErrorTubos, OSError):
            pass
        with self._cambio:
            if direccion in self._guardados:
                self._borrar(direccion)
        return None

    def guardar_transporte(self, clave: Clave, archivo: Path, duracion: float) -> AudioTransportado:
        """Se queda con un resultado ya comprobado. Antes de esto no está en la caché."""
        resumen = _resumir(archivo)
        with self._cambio:
            comunes = {
                "audio": self._medios.publicar(archivo),
                "duracion": duracion,
                "semitonos": clave.semitonos,
                "variante": clave.variante,
            }
            if clave.velocidad == 100:
                datos = AudioTransportado(**comunes)
            else:
                datos = AudioLento(**comunes, velocidad=clave.velocidad)
            self._guardar(datos, resumen)
            self._transportes[clave] = datos.audio
        return datos

    def _guardar(
        self,
        datos: AudioImportado | AudioTransportado,
        resumen: str = "",
        original: Path | None = None,
    ) -> None:
        ruta = self._medios.buscar(datos.audio)
        tamano = ruta.stat().st_size + (original.stat().st_size if original else 0)
        self._guardados[datos.audio] = _Guardado(
            datos, ruta, tamano, resumen=resumen, original=original
        )
        self._hacer_sitio()

    def _marcar_usado(self, direccion: str) -> None:
        self._guardados[direccion] = self._guardados.pop(direccion)

    def _hacer_sitio(self) -> None:
        """Conserva siempre lo que está en uso y lo que tiene delante el usuario.

        Eso es la última canción usada, el último transporte y la última versión lenta, aunque
        pasen del límite.
        """
        self._medios.borrar_retirados()
        a_la_vista = {type(g.datos): direccion for direccion, g in self._guardados.items()}
        ocupado = sum(guardado.tamano for guardado in self._guardados.values())
        for direccion, guardado in list(self._guardados.items()):
            if ocupado <= self._limite:
                return
            if guardado.usos or direccion in a_la_vista.values():
                continue
            ocupado -= guardado.tamano
            self._borrar(direccion)

    def _borrar(self, direccion: str) -> None:
        original = self._guardados.pop(direccion).original
        if original:
            self._medios.borrar(original)
        self._transportes = {c: d for c, d in self._transportes.items() if d != direccion}
        self._medios.retirar(direccion)
