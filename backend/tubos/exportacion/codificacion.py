"""Plan B: crea el vídeo con FFmpeg a partir de los fotogramas que dibuja la interfaz."""

from pathlib import Path

from tubos.errores import ErrorTubos
from tubos.exportacion.ffmpeg import ejecutar_ffmpeg, orden_ffmpeg
from tubos.servidor.entradas import EntradaFotogramas
from tubos.trabajos.contexto import ContextoTrabajo

_SEGUNDOS_ENTRE_CLAVES = 2
# Los fotogramas ya vienen en YUV: esto solo indica en el archivo cómo leer sus colores. Son
# los mismos que usa Chromium en la otra vía, bt709 con el rango completo.
_COLORES = "setparams=range=pc:colorspace=bt709:color_primaries=bt709:color_trc=iec61966-2-1"
_FALLO = ErrorTubos(
    "codificacion_fallida",
    "FFmpeg no ha podido crear el vídeo.",
    "Comprueba que queda espacio en el disco y vuelve a exportarlo.",
)


def abrir_entrada(ancho: int, alto: int, fotogramas: int) -> EntradaFotogramas:
    """Para fotogramas en YUV 4:2:0, con los planos seguidos. El tamaño debe ser par."""
    if ancho % 2 or alto % 2:
        raise ValueError(f"Tamaño impar: {ancho}x{alto}")
    return EntradaFotogramas(ancho * alto * 3 // 2, fotogramas)


def _orden(ancho: int, alto: int, fps: int, salida: Path) -> list[str | Path]:
    return orden_ffmpeg(
        *("-f", "rawvideo", "-pix_fmt", "yuv420p", "-video_size", f"{ancho}x{alto}"),
        *("-framerate", str(fps), "-i", "pipe:0", "-vf", _COLORES),
        *("-c:v", "libx264", "-preset", "veryfast", "-crf", "18"),
        # Sin fotogramas B, que obligan a empezar el archivo antes de cero y a que cada
        # reproductor lo corrija.
        *("-bf", "0", "-g", str(fps * _SEGUNDOS_ENTRE_CLAVES)),
        *("-fps_mode", "passthrough", "-f", "mp4", salida),
    )


def codificar_video(
    contexto: ContextoTrabajo, entrada: EntradaFotogramas, *, ancho: int, alto: int, fps: int
) -> Path:
    """Codifica los fotogramas que llegan a `entrada` y devuelve el MP4, sin audio.

    El archivo está en la carpeta del trabajo: hay que moverlo antes de que termine.
    """
    mensaje = "Creando el vídeo"
    contexto.avanzar(0, mensaje)
    codificados = 0

    def avanzar(campo: str, valor: int) -> None:
        nonlocal codificados
        if campo == "frame":
            codificados = valor
            contexto.avanzar(valor / entrada.total, mensaje)

    salida = contexto.carpeta / "video.mp4"
    ejecutar_ffmpeg(contexto, _orden(ancho, alto, fps, salida), avanzar, _FALLO, entrada.conectar)
    if codificados != entrada.total:
        raise ErrorTubos(
            _FALLO.codigo,
            f"{_FALLO.mensaje} Han salido {codificados} fotogramas de {entrada.total}.",
            _FALLO.solucion,
        )
    return salida
