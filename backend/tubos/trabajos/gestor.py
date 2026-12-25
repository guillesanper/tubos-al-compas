"""Registro de los trabajos en curso y terminados."""

import logging
import shutil
import threading
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from pydantic import BaseModel

from tubos.contratos import ErrorApi, EstadoTrabajo, Trabajo
from tubos.errores import ErrorTubos
from tubos.rutas import temporales_sin_acceso
from tubos.trabajos.contexto import ContextoTrabajo, TrabajoCancelado

registro = logging.getLogger(__name__)

Funcion = Callable[[ContextoTrabajo], BaseModel | None]
_TERMINADOS_GUARDADOS = 100
_FINALES = {EstadoTrabajo.COMPLETADO, EstadoTrabajo.CANCELADO, EstadoTrabajo.ERROR}


@dataclass
class _Entrada:
    datos: Trabajo
    hilo: threading.Thread | None = None
    cancelado: threading.Event = field(default_factory=threading.Event)


class GestorTrabajos:
    def __init__(self, temporales: Path) -> None:
        self._temporales = temporales
        self._entradas: dict[str, _Entrada] = {}
        self._cerrojo = threading.Lock()
        self._cerrado = False

    def iniciar(self, tipo: str, funcion: Funcion) -> str:
        job_id = uuid.uuid4().hex
        datos = Trabajo(
            job_id=job_id,
            tipo=tipo,
            estado=EstadoTrabajo.PENDIENTE,
            progreso=0,
            mensaje="En espera",
            resultado=None,
            error=None,
        )
        entrada = _Entrada(datos)
        entrada.hilo = threading.Thread(
            target=self._trabajar, args=(job_id, entrada, funcion), name=f"trabajo-{tipo}"
        )
        with self._cerrojo:
            if self._cerrado:
                raise ErrorTubos(
                    "aplicacion_cerrandose",
                    "La aplicación se está cerrando.",
                    "Vuelve a abrirla para continuar.",
                )
            self._olvidar_antiguos()
            self._entradas[job_id] = entrada
            entrada.hilo.start()
        return job_id

    def consultar(self, job_id: str) -> Trabajo:
        with self._cerrojo:
            return self._buscar(job_id).datos

    def cancelar(self, job_id: str) -> Trabajo:
        """Pide la cancelación. El trabajo pasa a «cancelado» cuando se detiene."""
        with self._cerrojo:
            entrada = self._buscar(job_id)
            entrada.cancelado.set()
            return entrada.datos

    def cerrar(self, espera: float = 10) -> None:
        """Cancela todo y espera a que terminen los procesos externos."""
        with self._cerrojo:
            self._cerrado = True
            entradas = list(self._entradas.values())
        for entrada in entradas:
            entrada.cancelado.set()
        for entrada in entradas:
            entrada.hilo.join(espera)
        shutil.rmtree(self._temporales, ignore_errors=True)

    def _buscar(self, job_id: str) -> _Entrada:
        try:
            return self._entradas[job_id]
        except KeyError:
            raise ErrorTubos(
                "trabajo_desconocido",
                "Esa tarea ya no existe.",
                "Vuelve a iniciarla.",
            ) from None

    def _olvidar_antiguos(self) -> None:
        terminados = [i for i, e in self._entradas.items() if e.datos.estado in _FINALES]
        for job_id in terminados[:-_TERMINADOS_GUARDADOS]:
            del self._entradas[job_id]

    def _actualizar(self, entrada: _Entrada, **cambios) -> None:
        with self._cerrojo:
            entrada.datos = entrada.datos.model_copy(update=cambios)

    def _trabajar(self, job_id: str, entrada: _Entrada, funcion: Funcion) -> None:
        carpeta = self._temporales / job_id
        try:
            try:
                carpeta.mkdir(parents=True)
            except OSError as fallo:
                raise temporales_sin_acceso(self._temporales) from fallo
            contexto = ContextoTrabajo(
                carpeta,
                entrada.cancelado,
                lambda progreso, mensaje: self._actualizar(
                    entrada, progreso=progreso, mensaje=mensaje
                ),
            )
            # Se llama a la función aunque ya se haya cancelado: así puede hacerse cargo
            # de los archivos que le esperan. Lo descubre en su primer `avanzar`.
            self._actualizar(entrada, estado=EstadoTrabajo.EN_CURSO, mensaje="En curso")
            resultado = funcion(contexto)
            final = {
                "estado": EstadoTrabajo.COMPLETADO,
                "progreso": 1.0,
                "mensaje": "Terminado",
                "resultado": resultado.model_dump(mode="json") if resultado else None,
            }
        except TrabajoCancelado:
            final = {"estado": EstadoTrabajo.CANCELADO, "mensaje": "Cancelado"}
        except ErrorTubos as fallo:
            final = self._con_error(fallo.codigo, fallo.mensaje, fallo.solucion)
        except Exception:
            registro.exception("Fallo inesperado en el trabajo «%s»", entrada.datos.tipo)
            final = self._con_error(
                "error_inesperado",
                "La tarea ha fallado por un error inesperado.",
                "Inténtalo de nuevo. Si se repite, reinicia la aplicación.",
            )
        # Los temporales se borran antes de anunciar el final.
        shutil.rmtree(carpeta, ignore_errors=True)
        self._actualizar(entrada, **final)

    @staticmethod
    def _con_error(codigo: str, mensaje: str, solucion: str) -> dict:
        error = ErrorApi(codigo=codigo, mensaje=mensaje, solucion=solucion)
        return {"estado": EstadoTrabajo.ERROR, "mensaje": mensaje, "error": error}
