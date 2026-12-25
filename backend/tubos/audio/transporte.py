"""Cambio de tono de una canción importada, con Rubber Band.

La entrada es siempre el WAV canónico, y el resultado tiene su mismo formato y su misma
duración: así vale para él todo lo que se calcule con la canción original.
"""

import os
import re
import wave
from pathlib import Path

from tubos.audio.almacen import AlmacenAudio, Clave
from tubos.audio.importacion import MUESTRAS_POR_SEGUNDO
from tubos.contratos import AudioTransportado, VarianteTransporte
from tubos.errores import ErrorTubos
from tubos.rutas import buscar_programa
from tubos.trabajos.contexto import ContextoTrabajo

SEMITONOS_MAXIMOS = 12
_DIFERENCIA_MAXIMA = 0.01
_BYTES_POR_MUESTRA = 2 * 2
_OPCIONES = {
    VarianteTransporte.R2: ("-2",),
    VarianteTransporte.R3: ("-3",),
    VarianteTransporte.R3_FORMANTES: ("-3", "-F"),
}
_AVANCE = re.compile(r"\s*(\d+)%")
# Rubber Band lee la canción dos veces. La primera, para estudiarla, es mucho más corta.
_PARTE_DEL_ESTUDIO = 0.1


class _Progreso:
    """Interpreta lo que escribe Rubber Band. Es igual en la 3.3 y en la 4.0."""

    def __init__(self, contexto: ContextoTrabajo) -> None:
        self._contexto = contexto
        self._estudiando = True
        self._mensaje = "Cambiando el tono"

    def leer(self, linea: str) -> None:
        # Sin salto de línea detrás del porcentaje: puede haber un aviso a continuación.
        if "Pass 1" in linea:
            self._estudiando = True
        elif "Pass 2" in linea:
            self._estudiando = False
        elif "Clipping detected" in linea:
            # Vuelve a empezar, con el volumen más bajo.
            self._mensaje = "Repitiendo con menos volumen para que no distorsione"
        elif avance := _AVANCE.match(linea):
            parte = int(avance[1]) / 100
            if self._estudiando:
                progreso = parte * _PARTE_DEL_ESTUDIO
            else:
                progreso = _PARTE_DEL_ESTUDIO + parte * (1 - _PARTE_DEL_ESTUDIO)
            self._contexto.avanzar(progreso, self._mensaje)


def comprobar_peticion(semitonos: int, variante: str) -> VarianteTransporte:
    entero = isinstance(semitonos, int) and not isinstance(semitonos, bool)
    if not entero or abs(semitonos) > SEMITONOS_MAXIMOS:
        raise ErrorTubos(
            "semitonos_no_validos",
            "No se puede transportar esa cantidad de semitonos.",
            f"Elige un número entero entre −{SEMITONOS_MAXIMOS} y {SEMITONOS_MAXIMOS}.",
        )
    try:
        return VarianteTransporte(variante)
    except ValueError:
        raise ErrorTubos(
            "variante_desconocida",
            "Esa forma de transportar no existe.",
            "Elige otra de la lista.",
        ) from None


def _comprobar_resultado(ruta: Path, muestras: int) -> float:
    """Devuelve la duración. Rubber Band no avisa si no ha podido escribir el archivo."""
    fallo = ErrorTubos(
        "transporte_incompleto",
        "No se ha podido crear el audio transportado entero.",
        "Comprueba que queda espacio en el disco y vuelve a intentarlo.",
    )
    try:
        with wave.open(str(ruta), "rb") as archivo:
            formato = archivo.getframerate(), archivo.getnchannels(), archivo.getsampwidth()
            obtenidas = archivo.getnframes()
    except (OSError, EOFError, wave.Error) as motivo:
        raise fallo from motivo
    if (
        formato != (MUESTRAS_POR_SEGUNDO, 2, 2)
        or abs(obtenidas - muestras) >= _DIFERENCIA_MAXIMA * MUESTRAS_POR_SEGUNDO
        or ruta.stat().st_size < obtenidas * _BYTES_POR_MUESTRA
    ):
        raise fallo
    return obtenidas / MUESTRAS_POR_SEGUNDO


def transportar_audio(
    contexto: ContextoTrabajo,
    almacen: AlmacenAudio,
    direccion: str,
    semitonos: int,
    variante: VarianteTransporte,
) -> AudioTransportado:
    """Transporta la canción importada con esa dirección, o recupera el resultado guardado."""
    contexto.avanzar(0, "Cambiando el tono")
    with almacen.usar_cancion(direccion) as (cancion, canonico):
        if semitonos == 0:
            # Rubber Band cambiaría un poco el sonido sin necesidad.
            return AudioTransportado(
                audio=cancion.audio, duracion=cancion.duracion, semitonos=0, variante=variante
            )
        clave = Clave(cancion.sha256, semitonos, variante)
        with almacen.reservar(contexto, clave):
            if guardado := almacen.buscar_transporte(clave):
                return guardado
            resultado = contexto.carpeta / "transporte.wav"
            contexto.ejecutar(
                [
                    buscar_programa("rubberband"),
                    *_OPCIONES[variante],
                    *("--pitch", str(semitonos)),
                    # En Windows, Rubber Band no entiende todas las letras que puede tener la
                    # ruta, como las del nombre del usuario. Los nombres relativos no llevan.
                    os.path.relpath(canonico, contexto.carpeta),
                    resultado.name,
                ],
                _Progreso(contexto).leer,
                carpeta=contexto.carpeta,
            )
            muestras = round(cancion.duracion * MUESTRAS_POR_SEGUNDO)
            duracion = _comprobar_resultado(resultado, muestras)
            return almacen.guardar_transporte(clave, resultado, duracion)
