"""Copia de un audio de la sesión en la carpeta que elige el usuario."""

from pathlib import Path

from tubos.contratos import AudioGuardado
from tubos.errores import ErrorTubos
from tubos.exportacion.parcial import escribir_aparte
from tubos.trabajos.contexto import ContextoTrabajo

_COPIAR_DE_UNA_VEZ = 1 << 20
_MENSAJE = "Guardando el audio"


def guardar_audio(contexto: ContextoTrabajo, audio: Path, destino: Path) -> AudioGuardado:
    """Lo guarda tal cual, en WAV: no pierde calidad ni cambia de duración."""
    contexto.avanzar(0, _MENSAJE)
    copiado = 0
    with escribir_aparte(destino) as parcial:
        try:
            total = audio.stat().st_size
            with audio.open("rb") as entrada, parcial.open("xb") as salida:
                while trozo := entrada.read(_COPIAR_DE_UNA_VEZ):
                    salida.write(trozo)
                    copiado += len(trozo)
                    contexto.avanzar(copiado / total, _MENSAJE)
        except OSError as fallo:
            raise ErrorTubos(
                "audio_no_guardado",
                "No se ha podido guardar el audio.",
                "Comprueba que la carpeta elegida sigue disponible y que queda espacio en el "
                "disco, y vuelve a intentarlo.",
            ) from fallo
    return AudioGuardado(ruta=str(destino), tamano=copiado)
