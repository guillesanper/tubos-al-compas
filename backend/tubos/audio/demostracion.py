"""Canción de demostración: el Himno de la alegría, de Beethoven.

El audio suena un tono por encima de los golpes a propósito: está en Re mayor y
los tubos en Do mayor. Sirve para probar el transporte.
"""

from itertools import accumulate
from pathlib import Path

from tubos.audio.sintesis import ACOMPANAMIENTO, TUBO, Sonido, escribir_wav, sintetizar
from tubos.contratos import Cancion, Escena
from tubos.instrumentos.tubos import tubos_diatonicos
from tubos.musica.compases import CambioCompas, TipoCompas
from tubos.musica.escena import Nota, construir_escena
from tubos.musica.tempo import TICKS_POR_NEGRA, CambioTempo, MapaTempo
from tubos.servidor import Medios
from tubos.trabajos.contexto import ContextoTrabajo

TITULO = "Himno de la alegría"
SEMITONOS_DEL_AUDIO = 2
TEMPO = MapaTempo([CambioTempo(0, 100)])

_DO, _RE, _MI, _FA, _SOL = 60, 62, 64, 65, 67
_N = TICKS_POR_NEGRA
_COMPAS = 4 * _N

# Nota y duración en ticks.
_FRASE = [(midi, _N) for midi in (_MI, _MI, _FA, _SOL, _SOL, _FA, _MI, _RE, _DO, _DO, _RE, _MI)]
_SEMICADENCIA = [(_MI, _N * 3 // 2), (_RE, _N // 2), (_RE, _N * 2)]
_CADENCIA = [(_RE, _N * 3 // 2), (_DO, _N // 2), (_DO, _N * 2)]
# El último Sol baja en el original a Sol3, que no tiene tubo.
_PUENTE = [
    *((_RE, _N), (_RE, _N), (_MI, _N), (_DO, _N)),
    *((_RE, _N), (_MI, _N // 2), (_FA, _N // 2), (_MI, _N), (_DO, _N)),
    *((_RE, _N), (_MI, _N // 2), (_FA, _N // 2), (_MI, _N), (_RE, _N)),
    *((_DO, _N), (_RE, _N), (_SOL, _N * 2)),
]
_MELODIA = _FRASE + _SEMICADENCIA + _FRASE + _CADENCIA + _PUENTE + _FRASE + _CADENCIA

# Un acorde cada dos negras, por debajo de los tubos.
_ACORDE_DO = (48, 52, 55)
_ACORDE_SOL = (43, 50, 55)
_FRASE_ACORDES = [_ACORDE_DO, _ACORDE_DO, _ACORDE_SOL, _ACORDE_DO, _ACORDE_DO, _ACORDE_SOL]
_ACORDES = [
    *(*_FRASE_ACORDES, _ACORDE_DO, _ACORDE_SOL),
    *(*_FRASE_ACORDES, _ACORDE_SOL, _ACORDE_DO),
    *(*[_ACORDE_SOL, _ACORDE_DO] * 3, _ACORDE_DO, _ACORDE_SOL),
    *(*_FRASE_ACORDES, _ACORDE_SOL, _ACORDE_DO),
]

_INICIOS = list(accumulate((ticks for _, ticks in _MELODIA), initial=0))
TICK_FINAL = _INICIOS.pop()


def crear_escena() -> Escena:
    return construir_escena(
        titulo=TITULO,
        tubos=tubos_diatonicos(),
        notas=[Nota(tick, midi) for tick, (midi, _) in zip(_INICIOS, _MELODIA, strict=True)],
        tempo=TEMPO,
        compases=[CambioCompas(0, TipoCompas(4, 4))],
        tick_final=TICK_FINAL,
    )


def crear_audio(ruta: Path) -> None:
    """Usa las mismas notas y el mismo tempo que la escena."""
    melodia = [
        Sonido(tick, ticks, midi + SEMITONOS_DEL_AUDIO, TUBO)
        for tick, (midi, ticks) in zip(_INICIOS, _MELODIA, strict=True)
    ]
    acompanamiento = [
        Sonido(i * _COMPAS // 2, _COMPAS // 2, midi + SEMITONOS_DEL_AUDIO, ACOMPANAMIENTO)
        for i, acorde in enumerate(_ACORDES)
        for midi in acorde
    ]
    escribir_wav(ruta, sintetizar(melodia + acompanamiento, TEMPO, TICK_FINAL))


def preparar_demostracion(contexto: ContextoTrabajo, medios: Medios) -> Cancion:
    contexto.avanzar(0, "Creando la demostración")
    ruta = contexto.carpeta / "demostracion.wav"
    crear_audio(ruta)
    contexto.comprobar_cancelacion()
    return Cancion(escena=crear_escena(), audio=medios.publicar(ruta))
