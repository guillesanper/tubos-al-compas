"""Importación de una canción: se decodifica una sola vez a un WAV canónico.

El WAV canónico tiene siempre 48 kHz, dos canales y 16 bits. Es lo que usan el
análisis, la reproducción, el transporte y la exportación. Su primera muestra es el
instante 0 de la escena. El original solo se lee.
"""

import hashlib
import mmap
import wave
from pathlib import Path

from tubos.audio.formatos import ArchivoDanado, Cabecera, leer_cabecera
from tubos.audio.formatos.cabecera import comprobar_duracion
from tubos.contratos import AudioImportado
from tubos.errores import ErrorTubos
from tubos.exportacion.ffmpeg import ejecutar_ffmpeg, orden_ffmpeg
from tubos.servidor import Medios
from tubos.trabajos.contexto import ContextoTrabajo

MUESTRAS_POR_SEGUNDO = 48_000
_BYTES_POR_SEGUNDO = MUESTRAS_POR_SEGUNDO * 2 * 2
# Un WAV no puede ocupar más de 4 GB. Son algo más de 6 horas.
_SEGUNDOS_MAXIMOS = (2**32 - 4096) // _BYTES_POR_SEGUNDO
_LEER_DE_UNA_VEZ = 1 << 20
_MENSAJE = "Preparando la canción"


def _calcular_sha256(contexto: ContextoTrabajo, ruta: Path) -> str:
    resumen = hashlib.sha256()
    with ruta.open("rb") as archivo:
        while trozo := archivo.read(_LEER_DE_UNA_VEZ):
            contexto.comprobar_cancelacion()
            resumen.update(trozo)
    return resumen.hexdigest()


def _leer_cabecera(ruta: Path) -> Cabecera | None:
    if ruta.stat().st_size == 0:
        raise ArchivoDanado("está vacío")
    with (
        ruta.open("rb") as archivo,
        # El sistema trae solo las partes que se miran.
        mmap.mmap(archivo.fileno(), 0, access=mmap.ACCESS_READ) as datos,
    ):
        return leer_cabecera(datos)


def _decodificar(
    contexto: ContextoTrabajo, origen: Path, cabecera: Cabecera, destino: Path
) -> None:
    if cabecera.canales == 1:
        # Al pasar de uno a dos canales por su cuenta, FFmpeg baja el volumen 3 dB.
        canales = "pan=stereo|c0=c0|c1=c0"
    else:
        canales = "aformat=channel_layouts=stereo"

    def avanzar(campo: str, valor: int) -> None:
        if campo != "out_time_us":
            return
        if valor / 1e6 > _SEGUNDOS_MAXIMOS:
            raise ErrorTubos(
                "audio_demasiado_largo",
                f"«{origen.name}» dura más de 6 horas.",
                "Recórtala con otro programa y vuelve a elegirla.",
            )
        if cabecera.segundos:
            contexto.avanzar(valor / 1e6 / cabecera.segundos, _MENSAJE)

    orden = orden_ffmpeg(
        # Con los daños de FLAC, la 9.1 dejaría un ruido en vez de un hueco, que sí se nota.
        *("-err_detect", "crccheck+explode", "-f", cabecera.formato, "-i", origen),
        # Solo el sonido: un MP3 puede traer además la carátula.
        *("-map", "0:a:0", "-map_metadata", "-1"),
        *("-af", f"aresample={MUESTRAS_POR_SEGUNDO},{canales}"),
        *("-c:a", "pcm_s16le", "-bitexact", "-f", "wav", destino),
    )
    fallo = ErrorTubos(
        "audio_no_se_puede_leer",
        f"No se ha podido leer «{origen.name}».",
        "Comprueba que se oye en otro programa y que queda espacio en el disco.",
    )
    ejecutar_ffmpeg(contexto, orden, avanzar, fallo)


def _medir(ruta: Path) -> float:
    with wave.open(str(ruta), "rb") as archivo:
        return archivo.getnframes() / archivo.getframerate()


def importar_audio(contexto: ContextoTrabajo, medios: Medios, origen: Path) -> AudioImportado:
    contexto.avanzar(0, _MENSAJE)
    canonico = contexto.carpeta / "cancion.wav"
    try:
        sha256 = _calcular_sha256(contexto, origen)
        cabecera = _leer_cabecera(origen)
        if cabecera is None:
            raise ErrorTubos(
                "audio_no_reconocido",
                f"«{origen.name}» no es una canción en MP3, WAV, FLAC u OGG.",
                "Elige otro archivo o conviértelo antes a uno de esos formatos.",
            )
        _decodificar(contexto, origen, cabecera, canonico)
        duracion = _medir(canonico)
        if not duracion:
            raise ArchivoDanado("no contiene ningún sonido")
        if cabecera.segundos is not None and cabecera.margen is not None:
            comprobar_duracion(duracion, cabecera.segundos, cabecera.margen)
    except ArchivoDanado as fallo:
        raise ErrorTubos(
            "audio_danado",
            f"«{origen.name}» está dañado o incompleto: {fallo}.",
            "Consigue otra copia. Si se oye bien en otro programa, "
            "conviértela con él a WAV y elige ese archivo.",
        ) from fallo
    except OSError as fallo:
        raise ErrorTubos(
            "audio_sin_acceso",
            f"No se puede abrir «{origen.name}».",
            "Comprueba que sigue en su sitio y que no lo tiene abierto otro programa.",
        ) from fallo
    return AudioImportado(
        nombre=origen.stem, audio=medios.publicar(canonico), duracion=duracion, sha256=sha256
    )


def copiar_original(contexto: ContextoTrabajo, origen: Path, sha256: str) -> Path:
    """Copia el archivo del usuario, que luego puede moverlo o borrarlo."""
    copia = contexto.carpeta / f"original{origen.suffix}"
    resumen = hashlib.sha256()
    try:
        with origen.open("rb") as entrada, copia.open("xb") as salida:
            while trozo := entrada.read(_LEER_DE_UNA_VEZ):
                contexto.comprobar_cancelacion()
                resumen.update(trozo)
                salida.write(trozo)
        if resumen.hexdigest() == sha256:
            return copia
        motivo = None
    except OSError as fallo:
        motivo = fallo
    raise ErrorTubos(
        "audio_sin_acceso",
        f"No se puede copiar «{origen.name}».",
        "Comprueba que sigue en su sitio, que no lo está cambiando otro programa y que queda "
        "espacio en el disco.",
    ) from motivo
