"""Puente entre la ventana y el backend. Solo transporta datos pequeños.

pywebview publica en JavaScript todos los métodos sin guion bajo. Cada uno
declara el modelo que devuelve, y de ahí se generan los tipos de TypeScript.
"""

import functools
import inspect
import logging
import platform
import threading
from collections.abc import Callable
from typing import Any, get_type_hints

from pydantic import BaseModel

from tubos import __version__
from tubos.audio.almacen import AlmacenAudio
from tubos.audio.demostracion import preparar_demostracion
from tubos.audio.deteccion import detectar_ritmo
from tubos.audio.importacion import copiar_original, importar_audio
from tubos.audio.onda import crear_onda
from tubos.audio.origenes import CancionesElegidas, Origenes
from tubos.audio.transporte import comprobar_peticion, comprobar_velocidad, transportar_audio
from tubos.contratos import (
    AudioGuardado,
    AudioTransportado,
    BusquedaCopia,
    CodificacionIniciada,
    CompasElegido,
    ContenidoProyecto,
    EleccionCancion,
    EleccionDestino,
    ErrorApi,
    Escena,
    EstadoAplicacion,
    Hecho,
    ImagenFondo,
    ImportacionIniciada,
    Instrumento,
    MidiGuardado,
    MidiLeido,
    NotasMidi,
    Partitura,
    Proyecto,
    ProyectoAbierto,
    ProyectoGuardado,
    RecepcionVideo,
    Ritmo,
    Trabajo,
    TrabajoIniciado,
    VideoGuardado,
    VideoRecibido,
)
from tubos.errores import ErrorTubos
from tubos.exportacion.audio import guardar_audio
from tubos.exportacion.codificacion import abrir_entrada, codificar_video
from tubos.exportacion.destinos import AUDIO, MIDI, Destinos
from tubos.exportacion.union import unir_video
from tubos.imagen import AlmacenImagenes
from tubos.instrumentos.tubos import crear_tubos, tubos_diatonicos
from tubos.midi import LecturasMidi, guardar_midi
from tubos.musica.compases import TipoCompas
from tubos.musica.partitura import componer_escena
from tubos.musica.ritmo import ajustar_tempo
from tubos.proyecto import Cierre, Copias, Proyectos
from tubos.servidor import Medios
from tubos.trabajos import GestorTrabajos
from tubos.trabajos.comprobacion import comprobar_programas
from tubos.trabajos.contexto import ContextoTrabajo

registro = logging.getLogger(__name__)


def _expuesto(metodo: Callable[..., BaseModel]) -> Callable[..., dict[str, Any]]:
    """Envuelve el resultado o el error en una respuesta uniforme."""

    tipos = [tipo for nombre, tipo in get_type_hints(metodo).items() if nombre != "return"]

    @functools.wraps(metodo)
    def envoltorio(self, *argumentos):
        try:
            # Los modelos llegan como diccionarios.
            argumentos = [
                tipo.model_validate(dato) if issubclass(tipo, BaseModel) else dato
                for tipo, dato in zip(tipos, argumentos, strict=True)
            ]
            datos = metodo(self, *argumentos).model_dump(mode="json")
            return {"ok": True, "datos": datos, "error": None}
        except ErrorTubos as fallo:
            error = ErrorApi(codigo=fallo.codigo, mensaje=fallo.mensaje, solucion=fallo.solucion)
        except Exception:
            registro.exception("Fallo inesperado en %s", metodo.__name__)
            error = ErrorApi(
                codigo="error_inesperado",
                mensaje="Ha ocurrido un error inesperado.",
                solucion="Inténtalo de nuevo. Si se repite, reinicia la aplicación.",
            )
        return {"ok": False, "datos": None, "error": error.model_dump(mode="json")}

    # pywebview lee los parámetros de la firma, no de la función envuelta.
    envoltorio.__signature__ = inspect.signature(metodo)
    return envoltorio


class Puente:
    def __init__(
        self,
        trabajos: GestorTrabajos,
        medios: Medios,
        destinos: Destinos,
        origenes: Origenes,
        origenes_proyecto: Origenes,
        origenes_midi: Origenes,
        origenes_imagen: Origenes,
        copias: Copias,
        cierre: Cierre,
    ) -> None:
        self._trabajos = trabajos
        self._medios = medios
        self._almacen = AlmacenAudio(medios)
        self._destinos = destinos
        self._canciones = CancionesElegidas(origenes)
        self._origenes_midi = origenes_midi
        self._origenes_imagen = origenes_imagen
        self._midis = LecturasMidi()
        self._imagenes = AlmacenImagenes(medios)
        self._proyectos = Proyectos(
            medios, self._almacen, self._imagenes, origenes_proyecto, destinos, copias
        )
        self._cierre = cierre
        self._interfaz_lista = threading.Event()

    @_expuesto
    def estado_aplicacion(self) -> EstadoAplicacion:
        """Primera llamada de la interfaz: indica que ha cargado bien."""
        self._interfaz_lista.set()
        return EstadoAplicacion(version=__version__, sistema=platform.system())

    @_expuesto
    def comprobar_programas(self) -> TrabajoIniciado:
        return TrabajoIniciado(job_id=self._trabajos.iniciar("comprobacion", comprobar_programas))

    @_expuesto
    def preparar_demostracion(self) -> TrabajoIniciado:
        """El resultado del trabajo es un `Proyecto`."""

        def preparar(contexto: ContextoTrabajo) -> Proyecto:
            return preparar_demostracion(contexto, self._medios, self._almacen)

        return TrabajoIniciado(job_id=self._trabajos.iniciar("demostracion", preparar))

    @_expuesto
    def elegir_cancion(self) -> EleccionCancion:
        """Pregunta qué canción usar. No responde hasta que se cierra el diálogo."""
        return EleccionCancion(cancion=self._canciones.elegir())

    @_expuesto
    def importar_cancion(self, cancion: str, compas: CompasElegido) -> TrabajoIniciado:
        """Abre la canción que se eligió, con el identificador que dio `elegir_cancion`.

        El resultado del trabajo es un `Proyecto`, todavía sin notas. Lleva el ritmo si se
        ha podido encontrar.
        """
        origen = self._canciones.buscar(cancion)
        tipo = TipoCompas(compas.numerador, compas.denominador)

        def importar(contexto: ContextoTrabajo) -> Proyecto:
            importada = importar_audio(contexto, self._medios, origen)
            original = copiar_original(contexto, origen, importada.sha256)
            self._almacen.guardar_cancion(importada, original)
            canonico = self._medios.buscar(importada.audio)
            onda = crear_onda(contexto, self._medios, canonico)
            ritmo, deteccion = detectar_ritmo(contexto, canonico, tipo)
            vacia = Partitura(ritmo=ritmo, notas=[])
            escena = componer_escena(
                importada.nombre, tubos_diatonicos(), vacia, importada.duracion
            )
            return Proyecto(
                cancion=importada, onda=onda, partitura=vacia, escena=escena, deteccion=deteccion
            )

        return TrabajoIniciado(job_id=self._trabajos.iniciar("importacion", importar))

    @_expuesto
    def abrir_proyecto(self) -> ImportacionIniciada:
        """Pregunta qué proyecto abrir. El resultado del trabajo es un `ProyectoAbierto`."""
        origen = self._proyectos.elegir_origen()
        if origen is None:
            return ImportacionIniciada(job_id=None)

        def abrir(contexto: ContextoTrabajo) -> ProyectoAbierto:
            return self._proyectos.abrir(contexto, origen)

        return ImportacionIniciada(job_id=self._trabajos.iniciar("apertura", abrir))

    @_expuesto
    def elegir_archivo_proyecto(self, titulo: str) -> EleccionDestino:
        """Pregunta dónde guardar el proyecto. El destino vale para guardarlo más veces."""
        return EleccionDestino(destino=self._proyectos.elegir_destino(titulo))

    @_expuesto
    def guardar_proyecto(
        self, audio: str, archivo: str, contenido: ContenidoProyecto
    ) -> TrabajoIniciado:
        """El resultado es un `ProyectoGuardado`.

        `audio` es la dirección de la canción importada y `archivo`, el identificador que
        dieron `abrir_proyecto` o `elegir_archivo_proyecto`.
        """

        def guardar(contexto: ContextoTrabajo) -> ProyectoGuardado:
            return self._proyectos.guardar(contexto, audio, archivo, contenido)

        return TrabajoIniciado(job_id=self._trabajos.iniciar("proyecto", guardar))

    @_expuesto
    def guardar_copia(self, audio: str, archivo: str, contenido: ContenidoProyecto) -> Hecho:
        """La copia automática. `archivo` está vacío si el proyecto no se ha guardado nunca."""
        self._proyectos.copiar(audio, archivo, contenido)
        return Hecho()

    @_expuesto
    def anunciar_cambios(self, sin_guardar: bool) -> Hecho:
        """Dice si al cerrar hay algo que perder. Si no lo hay, borra la copia automática."""
        self._cierre.anunciar(sin_guardar)
        if not sin_guardar:
            self._proyectos.olvidar_cambios()
        return Hecho()

    @_expuesto
    def buscar_copia(self) -> BusquedaCopia:
        """La que quedó si la aplicación se cerró mal."""
        return BusquedaCopia(copia=self._proyectos.buscar_copia())

    @_expuesto
    def recuperar_copia(self) -> TrabajoIniciado:
        """El resultado es un `ProyectoAbierto`. La copia sigue ahí hasta que se descarta."""
        return TrabajoIniciado(
            job_id=self._trabajos.iniciar("recuperacion", self._proyectos.recuperar)
        )

    @_expuesto
    def descartar_copia(self) -> Hecho:
        self._proyectos.descartar_copia()
        return Hecho()

    @_expuesto
    def cerrar_ventana(self) -> Hecho:
        """Cierra sin preguntar. Lo que no esté guardado se pierde."""
        self._cierre.permitir()
        return Hecho()

    @_expuesto
    def componer_escena(
        self,
        titulo: str,
        duracion: float,
        partitura: Partitura,
        semitonos: int,
        instrumento: Instrumento,
    ) -> Escena:
        """La escena de una canción después de cambiar su ritmo, sus notas, su tono o los tubos.

        `semitonos` es lo transportado que está el audio que se oye.
        """
        return componer_escena(
            titulo, crear_tubos(instrumento.tubos), partitura, duracion, semitonos
        )

    @_expuesto
    def ajustar_tempo(self, ritmo: Ritmo, otro_compas: float) -> Ritmo:
        """Calcula el tempo sabiendo en qué segundo empieza otro compás."""
        return ajustar_tempo(ritmo, otro_compas)

    @_expuesto
    def importar_midi(self) -> ImportacionIniciada:
        """Pregunta qué archivo leer. El resultado del trabajo es un `MidiLeido`."""
        origen = self._origenes_midi.elegir()
        if origen is None:
            return ImportacionIniciada(job_id=None)

        def leer(contexto: ContextoTrabajo) -> MidiLeido:
            return self._midis.leer(contexto, origen)

        return ImportacionIniciada(job_id=self._trabajos.iniciar("midi", leer))

    @_expuesto
    def leer_pista_midi(self, midi: str, pista: int) -> NotasMidi:
        """`midi` es el identificador de un `MidiLeido` y `pista`, la posición en su lista."""
        return self._midis.leer_pista(midi, pista)

    @_expuesto
    def elegir_destino_midi(self, titulo: str) -> EleccionDestino:
        """Pregunta dónde guardar las notas. No responde hasta que se cierra el diálogo."""
        return EleccionDestino(destino=self._destinos.elegir(titulo, MIDI))

    @_expuesto
    def exportar_midi(
        self, titulo: str, partitura: Partitura, semitonos: int, destino: str
    ) -> MidiGuardado:
        """Guarda las notas tal como suenan con la canción transportada esos `semitonos`."""
        return guardar_midi(self._destinos.retirar(destino, MIDI), titulo, partitura, semitonos)

    @_expuesto
    def elegir_imagen(self) -> ImportacionIniciada:
        """Pregunta qué imagen poner de fondo. El resultado del trabajo es una `ImagenFondo`."""
        origen = self._origenes_imagen.elegir()
        if origen is None:
            return ImportacionIniciada(job_id=None)

        def preparar(contexto: ContextoTrabajo) -> ImagenFondo:
            return self._imagenes.preparar(contexto, origen)

        return ImportacionIniciada(job_id=self._trabajos.iniciar("imagen", preparar))

    @_expuesto
    def transportar_cancion(self, audio: str, semitonos: int, variante: str) -> TrabajoIniciado:
        """Cambia de tono una canción importada. El resultado es un `AudioTransportado`.

        `audio` es la dirección que dio la importación, nunca la de otro transporte, y
        `variante`, un valor de `VarianteTransporte`.
        """
        elegida = comprobar_peticion(semitonos, variante)

        def transportar(contexto: ContextoTrabajo) -> AudioTransportado:
            return transportar_audio(contexto, self._almacen, audio, semitonos, elegida)

        return TrabajoIniciado(job_id=self._trabajos.iniciar("transporte", transportar))

    @_expuesto
    def ralentizar_cancion(
        self, audio: str, semitonos: int, variante: str, velocidad: int
    ) -> TrabajoIniciado:
        """Prepara una versión más lenta, sin cambiar el tono. El resultado es un `AudioLento`.

        Los tres primeros son los de `transportar_cancion`, y `velocidad`, un tanto por ciento.
        """
        elegida = comprobar_peticion(semitonos, variante)
        comprobar_velocidad(velocidad)

        def ralentizar(contexto: ContextoTrabajo) -> AudioTransportado:
            return transportar_audio(contexto, self._almacen, audio, semitonos, elegida, velocidad)

        return TrabajoIniciado(job_id=self._trabajos.iniciar("ralentizado", ralentizar))

    @_expuesto
    def elegir_destino_audio(self, titulo: str) -> EleccionDestino:
        """Pregunta dónde guardar el audio. No responde hasta que se cierra el diálogo."""
        return EleccionDestino(destino=self._destinos.elegir(titulo, AUDIO))

    @_expuesto
    def guardar_audio(self, audio: str, destino: str) -> TrabajoIniciado:
        """Guarda una canción importada o transportada. El resultado es un `AudioGuardado`.

        `audio` es su dirección y `destino`, un identificador de `elegir_destino_audio`.
        """

        def guardar(contexto: ContextoTrabajo) -> AudioGuardado:
            with self._almacen.usar(audio) as (_, ruta):
                return guardar_audio(contexto, ruta, self._destinos.retirar(destino, AUDIO))

        return TrabajoIniciado(job_id=self._trabajos.iniciar("guardado", guardar))

    @_expuesto
    def abrir_recepcion_video(self) -> RecepcionVideo:
        """La interfaz envía el vídeo a la dirección devuelta, no por el puente."""
        return self._medios.abrir_recepcion()

    @_expuesto
    def codificar_video(
        self, ancho: int, alto: int, fps: int, fotogramas: int
    ) -> CodificacionIniciada:
        """Crea el vídeo con FFmpeg, para los equipos en los que no puede la interfaz.

        El trabajo espera los fotogramas en la dirección devuelta y acaba al recibirlos todos.
        """
        entrada = abrir_entrada(ancho, alto, fotogramas)
        direccion = self._medios.abrir_entrada(entrada)

        def codificar(contexto: ContextoTrabajo) -> VideoRecibido:
            try:
                video = codificar_video(contexto, entrada, ancho=ancho, alto=alto, fps=fps)
                return self._medios.recibir(video)
            finally:
                self._medios.cerrar_entrada(direccion, entrada)

        job_id = self._trabajos.iniciar("codificacion", codificar)
        return CodificacionIniciada(job_id=job_id, direccion=direccion)

    @_expuesto
    def elegir_destino(self, titulo: str) -> EleccionDestino:
        """Pregunta dónde guardar el vídeo. No responde hasta que se cierra el diálogo."""
        return EleccionDestino(destino=self._destinos.elegir(titulo))

    @_expuesto
    def unir_video(
        self,
        video: str,
        tamano: int,
        audio: str,
        anticipacion: float,
        duracion: float,
        destino: str,
    ) -> TrabajoIniciado:
        """Crea el archivo final. El resultado del trabajo es un `VideoGuardado`.

        `video` y `destino` son identificadores y `audio`, la dirección de la canción
        importada o transportada.
        `anticipacion` es la que se usó al crear el vídeo y `duracion`, la del vídeo.
        """

        def unir(contexto: ContextoTrabajo) -> VideoGuardado:
            # Lo primero, para que el vídeo recibido se borre con el trabajo pase lo que pase.
            propio = contexto.carpeta / "video.mp4"
            self._medios.completar_recepcion(video, tamano).replace(propio)
            with self._almacen.usar(audio) as (_, ruta):
                return unir_video(
                    contexto,
                    propio,
                    ruta,
                    anticipacion=anticipacion,
                    duracion=duracion,
                    destino=self._destinos.retirar(destino),
                )

        return TrabajoIniciado(job_id=self._trabajos.iniciar("union", unir))

    @_expuesto
    def consultar_trabajo(self, job_id: str) -> Trabajo:
        return self._trabajos.consultar(job_id)

    @_expuesto
    def cancelar_trabajo(self, job_id: str) -> Trabajo:
        return self._trabajos.cancelar(job_id)

    def _cerrar(self) -> None:
        """Al terminar la aplicación. Si había cambios que nadie ha descartado, su copia queda."""
        if not self._cierre.sin_guardar:
            self._proyectos.olvidar_cambios()
        self._proyectos.cerrar()
