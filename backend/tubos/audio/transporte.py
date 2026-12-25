"""Cambio de tono y de velocidad de una canción importada, con Rubber Band.

La entrada es siempre el WAV canónico, y el resultado tiene su mismo formato. Si no se cambia
la velocidad, dura lo mismo: así vale para él todo lo que se calcule con la canción original.

Al cambiar el tono, los picos crecen. Rubber Band baja entonces el volumen, pero no más de
2,5 dB, y lo que sobre lo recorta sin avisar. Por eso trabaja con una copia de 32 bits que
tiene margen de sobra, y el volumen se ajusta después, solo si hace falta.
"""

import re
import wave
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import numpy as np

from tubos.audio.almacen import AlmacenAudio, Clave
from tubos.audio.importacion import MUESTRAS_POR_SEGUNDO
from tubos.contratos import AudioTransportado, VarianteTransporte
from tubos.errores import ErrorTubos
from tubos.rutas import buscar_programa
from tubos.trabajos.contexto import ContextoTrabajo

SEMITONOS_MAXIMOS = 12
VELOCIDADES = (75, 50)
"""En tanto por ciento, las que se pueden pedir además de la normal."""
_DIFERENCIA_MAXIMA = 0.01
_CANALES = 2
_BYTES_CON_MARGEN = 4
_MARGEN = 1 << 13
"""Por cuánto se multiplican las muestras de 16 bits al pasarlas a 32: quedan 18 dB libres."""
_PICO_MAXIMO = 2**15 - 1
_MUESTRAS_MAXIMAS = (2**32 - 4096) // (_CANALES * _BYTES_CON_MARGEN)
"""Un WAV no puede ocupar más de 4 GB. Son algo más de 3 horas."""
_MUESTRAS_MINIMAS = MUESTRAS_POR_SEGUNDO
"""Con unas pocas, el motor R3 no devuelve nada. Lo que falta se rellena con silencio."""
_LEER_DE_UNA_VEZ = 1 << 18
_OPCIONES = {
    VarianteTransporte.R2: ("-2",),
    VarianteTransporte.R3: ("-3",),
    VarianteTransporte.R3_FORMANTES: ("-3", "-F"),
}
_AVANCE = re.compile(r"\s*(\d+)%")
# Rubber Band lee la canción dos veces. La primera, para estudiarla, es mucho más corta.
_PARTE_DEL_ESTUDIO = 0.1
_PARTE_DE_RUBBER_BAND = 0.95
_MENSAJE = "Cambiando el tono"
_MENSAJE_LENTO = "Preparando la versión lenta"


class _Progreso:
    """Interpreta lo que escribe Rubber Band. Es igual en la 3.3 y en la 4.0."""

    def __init__(self, contexto: ContextoTrabajo, mensaje: str) -> None:
        self._contexto = contexto
        self._mensaje = mensaje
        self._estudiando = True

    def leer(self, linea: str) -> None:
        # Sin salto de línea detrás del porcentaje: puede haber un aviso a continuación.
        if "Pass 1" in linea:
            self._estudiando = True
        elif "Pass 2" in linea:
            self._estudiando = False
        elif avance := _AVANCE.match(linea):
            parte = int(avance[1]) / 100
            if self._estudiando:
                progreso = parte * _PARTE_DEL_ESTUDIO
            else:
                progreso = _PARTE_DEL_ESTUDIO + parte * (1 - _PARTE_DEL_ESTUDIO)
            self._contexto.avanzar(progreso * _PARTE_DE_RUBBER_BAND, self._mensaje)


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


def comprobar_velocidad(velocidad: int) -> int:
    if velocidad not in VELOCIDADES:
        raise ErrorTubos(
            "velocidad_no_valida",
            "No se puede oír la canción a esa velocidad.",
            f"Elige {' o '.join(f'{v} %' for v in VELOCIDADES)}.",
        )
    return velocidad


def _leer_trozos(
    contexto: ContextoTrabajo, archivo: wave.Wave_read, muestras: int
) -> Iterator[np.ndarray]:
    """Las primeras muestras, con los canales alternados. Falla si faltan en el archivo."""
    ancho = archivo.getsampwidth()
    while muestras > 0:
        contexto.comprobar_cancelacion()
        pedidas = min(muestras, _LEER_DE_UNA_VEZ)
        datos = archivo.readframes(pedidas)
        if len(datos) < pedidas * _CANALES * ancho:
            raise EOFError
        muestras -= pedidas
        yield np.frombuffer(datos, f"<i{ancho}")


@contextmanager
def _escribir_wav(ruta: Path, bytes_por_muestra: int) -> Iterator[wave.Wave_write]:
    with wave.open(str(ruta), "wb") as archivo:
        archivo.setnchannels(_CANALES)
        archivo.setsampwidth(bytes_por_muestra)
        archivo.setframerate(MUESTRAS_POR_SEGUNDO)
        yield archivo


def _copiar_con_margen(
    contexto: ContextoTrabajo, canonico: Path, destino: Path, muestras: int
) -> None:
    with (
        wave.open(str(canonico), "rb") as origen,
        _escribir_wav(destino, _BYTES_CON_MARGEN) as copia,
    ):
        for trozo in _leer_trozos(contexto, origen, muestras):
            copia.writeframesraw((trozo.astype("<i4") * _MARGEN).tobytes())
        relleno = max(0, _MUESTRAS_MINIMAS - muestras)
        copia.writeframesraw(bytes(relleno * _CANALES * _BYTES_CON_MARGEN))


def _incompleto() -> ErrorTubos:
    return ErrorTubos(
        "transporte_incompleto",
        "No se ha podido crear el audio entero.",
        "Comprueba que queda espacio en el disco y vuelve a intentarlo.",
    )


def _ajustar_volumen(
    contexto: ContextoTrabajo, resultado: Path, destino: Path, muestras: int, esperadas: int
) -> None:
    """Pasa el resultado a 16 bits. Si no cabe, baja toda la canción lo justo.

    Comprueba que está entero: Rubber Band no avisa si no ha podido escribirlo.
    """
    with wave.open(str(resultado), "rb") as origen:
        formato = origen.getframerate(), origen.getnchannels(), origen.getsampwidth()
        obtenidas = min(muestras, origen.getnframes())
        if (
            formato != (MUESTRAS_POR_SEGUNDO, _CANALES, _BYTES_CON_MARGEN)
            or abs(origen.getnframes() - esperadas) >= _DIFERENCIA_MAXIMA * MUESTRAS_POR_SEGUNDO
        ):
            raise _incompleto()
        pico = 0
        for trozo in _leer_trozos(contexto, origen, obtenidas):
            pico = max(pico, int(trozo.max()), -int(trozo.min()))
        factor = min(1 / _MARGEN, _PICO_MAXIMO / max(pico, 1))
        origen.rewind()
        with _escribir_wav(destino, 2) as final:
            for trozo in _leer_trozos(contexto, origen, obtenidas):
                final.writeframesraw(np.round(trozo * factor).astype("<i2").tobytes())
            # Dura exactamente lo que debe.
            final.writeframesraw(bytes((muestras - obtenidas) * _CANALES * 2))


def transportar_audio(
    contexto: ContextoTrabajo,
    almacen: AlmacenAudio,
    direccion: str,
    semitonos: int,
    variante: VarianteTransporte,
    velocidad: int = 100,
) -> AudioTransportado:
    """Transporta la canción importada con esa dirección, o recupera el resultado guardado.

    Con otra `velocidad`, en tanto por ciento, el resultado es un `AudioLento`.
    """
    contexto.avanzar(0, _MENSAJE if velocidad == 100 else _MENSAJE_LENTO)
    with almacen.usar_cancion(direccion) as (cancion, canonico):
        if semitonos == 0 and velocidad == 100:
            # Rubber Band cambiaría un poco el sonido sin necesidad.
            return AudioTransportado(
                audio=cancion.audio, duracion=cancion.duracion, semitonos=0, variante=variante
            )
        clave = Clave(cancion.sha256, semitonos, variante, velocidad)
        with almacen.reservar(contexto, clave):
            if guardado := almacen.buscar_transporte(clave):
                return guardado
            try:
                resultado = _transformar(contexto, canonico, cancion.duracion, clave)
                duracion = cancion.duracion
                if velocidad != 100:
                    duracion = _estirar(_contar(duracion), velocidad) / MUESTRAS_POR_SEGUNDO
                return almacen.guardar_transporte(clave, resultado, duracion)
            except (OSError, EOFError, wave.Error) as fallo:
                raise _incompleto() from fallo


def _contar(duracion: float) -> int:
    return round(duracion * MUESTRAS_POR_SEGUNDO)


def _estirar(muestras: int, velocidad: int) -> int:
    return round(muestras * 100 / velocidad)


def _transformar(contexto: ContextoTrabajo, canonico: Path, duracion: float, clave: Clave) -> Path:
    muestras = _contar(duracion)
    finales = _estirar(muestras, clave.velocidad)
    if muestras > _MUESTRAS_MAXIMAS:
        raise ErrorTubos(
            "cancion_demasiado_larga",
            "No se puede transportar una canción de más de 3 horas.",
            "Recórtala con otro programa y vuelve a elegirla.",
        )
    if finales > _MUESTRAS_MAXIMAS:
        raise ErrorTubos(
            "cancion_demasiado_larga",
            "La canción es demasiado larga para oírla tan despacio.",
            "Elige una velocidad mayor.",
        )
    lenta = clave.velocidad != 100
    entrada = contexto.carpeta / "entrada.wav"
    salida = contexto.carpeta / "salida.wav"
    _copiar_con_margen(contexto, canonico, entrada, muestras)
    contexto.ejecutar(
        [
            buscar_programa("rubberband"),
            *_OPCIONES[clave.variante],
            *("--pitch", str(clave.semitonos)),
            *(("--time", f"{100 / clave.velocidad:.12f}") if lenta else ()),
            # En Windows, Rubber Band no entiende todas las letras que puede tener la
            # ruta, como las del nombre del usuario. Los nombres relativos no llevan.
            entrada.name,
            salida.name,
        ],
        _Progreso(contexto, _MENSAJE_LENTO if lenta else _MENSAJE).leer,
        carpeta=contexto.carpeta,
    )
    # Con canciones largas ocupa mucho, y ya no hace falta.
    entrada.unlink()
    resultado = contexto.carpeta / "transporte.wav"
    esperadas = _estirar(max(muestras, _MUESTRAS_MINIMAS), clave.velocidad)
    _ajustar_volumen(contexto, salida, resultado, finales, esperadas)
    return resultado
