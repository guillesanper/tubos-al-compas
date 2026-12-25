"""MP3: tramas seguidas y, a veces, una etiqueta que dice cuántas son."""

import re
from dataclasses import dataclass

from tubos.audio.formatos.cabecera import (
    ArchivoDanado,
    Cabecera,
    Datos,
    comprobar_duracion,
    saltar_id3,
)

_KILOBITS_MPEG1 = (32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320)
_KILOBITS_MPEG2 = (8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160)
_FRECUENCIAS = (44_100, 48_000, 32_000)
_CAPA_III = 0b01
_MONO = 0b11
_SINCRONIA = re.compile(rb"\xff[\xe0-\xff]")
# Con menos tramas seguidas podría ser una casualidad en un archivo de otro tipo.
_SEGUIDAS = 3
_BUSCAR_EN = 1 << 16
# Algunos programas cuentan de más la trama de la etiqueta o la última.
_TRAMAS_DE_MARGEN = 2


@dataclass(frozen=True)
class _Trama:
    frecuencia: int
    canales: int
    muestras: int
    tamano: int


def _leer_trama(datos: Datos, posicion: int) -> _Trama | None:
    bytes_ = datos[posicion : posicion + 4]
    if len(bytes_) < 4:
        return None
    campos = int.from_bytes(bytes_, "big")
    version = campos >> 19 & 0b11
    kilobits, frecuencia = campos >> 12 & 0b1111, campos >> 10 & 0b11
    if (
        campos >> 21 != 0x7FF
        or version == 0b01
        or campos >> 17 & 0b11 != _CAPA_III
        or kilobits in (0, 15)
        or frecuencia == 3
    ):
        return None
    es_mpeg1 = version == 0b11
    por_segundo = _FRECUENCIAS[frecuencia] // {0b11: 1, 0b10: 2, 0b00: 4}[version]
    muestras = 1152 if es_mpeg1 else 576
    bits = (_KILOBITS_MPEG1 if es_mpeg1 else _KILOBITS_MPEG2)[kilobits - 1] * 1000
    return _Trama(
        frecuencia=por_segundo,
        canales=1 if campos >> 6 & 0b11 == _MONO else 2,
        muestras=muestras,
        tamano=muestras // 8 * bits // por_segundo + (campos >> 9 & 1),
    )


def _buscar_tramas(datos: Datos, desde: int, hasta: int) -> int | None:
    """Devuelve la primera posición con varias tramas seguidas."""
    for encontrada in _SINCRONIA.finditer(datos, desde, min(hasta, len(datos))):
        posicion = encontrada.start()
        for _ in range(_SEGUIDAS):
            trama = _leer_trama(datos, posicion)
            if trama is None:
                break
            posicion += trama.tamano
        else:
            return encontrada.start()
    return None


def _leer_etiqueta(datos: Datos, inicio: int, trama: _Trama) -> tuple[int, int] | None:
    """Tramas del archivo y muestras de relleno, según la etiqueta Xing de LAME."""
    if trama.muestras == 1152:
        marca = inicio + 4 + (17 if trama.canales == 1 else 32)
    else:
        marca = inicio + 4 + (9 if trama.canales == 1 else 17)
    if datos[marca : marca + 4] not in (b"Xing", b"Info"):
        return None
    campos = int.from_bytes(datos[marca + 4 : marca + 8], "big")
    if not campos & 1:
        return None
    tramas = int.from_bytes(datos[marca + 8 : marca + 12], "big")
    lame = marca + 12 + (4 if campos & 2 else 0) + (100 if campos & 4 else 0)
    lame += 4 if campos & 8 else 0
    if not datos[lame : lame + 4].strip(b"\0"):
        return tramas, 0
    relleno = int.from_bytes(datos[lame + 21 : lame + 24], "big")
    return tramas, (relleno >> 12) + (relleno & 0xFFF)


def _contar_tramas(datos: Datos, inicio: int, primera: _Trama) -> int:
    """Recorre el archivo entero, para encontrar los trozos que FFmpeg se saltaría."""
    tramas = 0
    posicion = inicio
    while posicion < len(datos):
        trama = _leer_trama(datos, posicion)
        if trama and trama.frecuencia == primera.frecuencia:
            posicion += trama.tamano
            if posicion > len(datos):
                raise ArchivoDanado("le falta el final")
            tramas += 1
            continue
        # Los MP3 unidos uno tras otro tienen etiquetas en medio.
        siguiente = saltar_id3(datos, posicion)
        if siguiente > posicion:
            posicion = siguiente
            continue
        # Lo normal es que sean etiquetas del final. Si después hay más música, es un daño.
        if _buscar_tramas(datos, posicion, len(datos)) is not None:
            raise ArchivoDanado("hay un trozo que no se puede leer")
        break
    return tramas


def leer(datos: Datos, desde: int) -> Cabecera | None:
    inicio = _buscar_tramas(datos, desde, desde + _BUSCAR_EN)
    if inicio is None:
        return None
    primera = _leer_trama(datos, inicio)
    tramas = _contar_tramas(datos, inicio, primera)
    muestras = tramas * primera.muestras
    etiqueta = _leer_etiqueta(datos, inicio, primera)
    margen = _TRAMAS_DE_MARGEN * primera.muestras / primera.frecuencia
    if etiqueta:
        declaradas, relleno = etiqueta
        # La trama de la etiqueta no suena.
        muestras = declaradas * primera.muestras
        leidas = (tramas - 1) * primera.muestras
        comprobar_duracion(leidas / primera.frecuencia, muestras / primera.frecuencia, margen)
        muestras = max(0, muestras - relleno)
    return Cabecera("mp3", primera.canales, muestras / primera.frecuencia, margen)
