"""Los proyectos que abre y guarda el usuario en esta ventana."""

import secrets
import threading
from pathlib import Path

from tubos.audio.almacen import AlmacenAudio
from tubos.audio.origenes import Origenes
from tubos.contratos import (
    ContenidoProyecto,
    CopiaEncontrada,
    Destino,
    ProyectoAbierto,
    ProyectoGuardado,
)
from tubos.errores import ErrorTubos
from tubos.exportacion.destinos import PROYECTO, Destinos
from tubos.imagen import AlmacenImagenes
from tubos.proyecto.apertura import montar_proyecto
from tubos.proyecto.archivo import (
    ProyectoLeido,
    copiar_cancion,
    escribir_proyecto,
    leer_proyecto,
    proyecto_danado,
)
from tubos.proyecto.copias import Copias
from tubos.proyecto.formato import ProyectoDanado, extension
from tubos.servidor import Medios
from tubos.trabajos.contexto import ContextoTrabajo


class Proyectos:
    """Recuerda de qué archivo es cada proyecto.

    La interfaz solo recibe un identificador, como con los vídeos: no puede pedir que se
    escriba en una ruta que no haya elegido el usuario. Un identificador vacío es que el
    proyecto todavía no está guardado.
    """

    def __init__(
        self,
        medios: Medios,
        almacen: AlmacenAudio,
        imagenes: AlmacenImagenes,
        origenes: Origenes,
        destinos: Destinos,
        copias: Copias,
    ) -> None:
        self._medios = medios
        self._almacen = almacen
        self._imagenes = imagenes
        self._origenes = origenes
        self._destinos = destinos
        self._copias = copias
        self._archivos: dict[str, Path] = {}
        self._cerrojo = threading.Lock()

    def elegir_origen(self) -> Path | None:
        return self._origenes.elegir()

    def elegir_destino(self, titulo: str) -> Destino | None:
        elegido = self._destinos.elegir(titulo, PROYECTO)
        return elegido and self._anotar(self._destinos.retirar(elegido.id, PROYECTO))

    def _anotar(self, ruta: Path) -> Destino:
        identificador = secrets.token_urlsafe(16)
        with self._cerrojo:
            self._archivos[identificador] = ruta
        return Destino(id=identificador, ruta=str(ruta))

    def _buscar(self, identificador: str) -> Path:
        with self._cerrojo:
            ruta = self._archivos.get(identificador)
        if ruta is None:
            raise ErrorTubos(
                "proyecto_desconocido",
                "No se sabe dónde guardar el proyecto.",
                "Usa «Guardar como» y elige una carpeta.",
            )
        return ruta

    def abrir(self, contexto: ContextoTrabajo, origen: Path) -> ProyectoAbierto:
        return self._montar(contexto, leer_proyecto(contexto, origen), self._anotar(origen))

    def _montar(
        self, contexto: ContextoTrabajo, leido: ProyectoLeido, archivo: Destino | None
    ) -> ProyectoAbierto:
        return montar_proyecto(
            contexto, self._medios, self._almacen, self._imagenes, leido, archivo
        )

    def guardar(
        self, contexto: ContextoTrabajo, audio: str, archivo: str, contenido: ContenidoProyecto
    ) -> ProyectoGuardado:
        destino = self._buscar(archivo)
        imagen = self._imagenes.buscar(contenido.imagen)
        with self._almacen.usar_original(audio) as (cancion, original):
            return escribir_proyecto(contexto, destino, cancion, original, contenido, imagen)

    def copiar(self, audio: str, archivo: str, contenido: ContenidoProyecto) -> None:
        """La copia automática."""
        ruta = self._buscar(archivo) if archivo else None
        imagen = self._imagenes.buscar(contenido.imagen)
        with self._almacen.usar_original(audio) as (cancion, original):
            self._copias.guardar(cancion, original, contenido, imagen, ruta)

    def buscar_copia(self) -> CopiaEncontrada | None:
        copia = self._copias.buscar()
        if copia is None:
            return None
        return CopiaEncontrada(
            titulo=copia.datos.contenido.titulo or copia.datos.cancion.nombre,
            ruta=str(copia.archivo) if copia.archivo else None,
            fecha=copia.fecha,
        )

    def recuperar(self, contexto: ContextoTrabajo) -> ProyectoAbierto:
        """La copia encontrada no se borra: eso se pide aparte, cuando ya hay otra."""
        copia = self._copias.buscar()
        if copia is None:
            raise ErrorTubos(
                "copia_desconocida",
                "Esa copia ya no está.",
                "Abre el último proyecto que guardaste.",
            )
        cancion = copia.datos.cancion
        original = contexto.carpeta / f"original{extension(cancion.archivo)}"
        try:
            with copia.cancion.open("rb") as entrada, original.open("xb") as salida:
                total = copia.cancion.stat().st_size
                copiar_cancion(
                    contexto, entrada, salida, cancion.sha256, total, "Recuperando el trabajo"
                )
        except (OSError, ProyectoDanado) as fallo:
            raise proyecto_danado(
                cancion.nombre, "no se puede leer la copia de su canción"
            ) from fallo
        archivo = self._anotar(copia.archivo) if copia.archivo else None
        return self._montar(contexto, ProyectoLeido(copia.datos, original, copia.imagen), archivo)

    def descartar_copia(self) -> None:
        self._copias.descartar()

    def olvidar_cambios(self) -> None:
        """Ya no hay nada sin guardar: la copia sobra."""
        self._copias.borrar()

    def cerrar(self) -> None:
        self._copias.cerrar()
