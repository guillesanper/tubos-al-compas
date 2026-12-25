"""De los datos de un proyecto y su canción a lo que se ve y se oye."""

from pathlib import Path

from tubos.audio.almacen import AlmacenAudio
from tubos.audio.importacion import importar_audio
from tubos.audio.onda import crear_onda
from tubos.audio.transporte import transportar_audio
from tubos.contratos import Destino, Proyecto, ProyectoAbierto
from tubos.errores import ErrorTubos
from tubos.instrumentos.tubos import crear_tubos
from tubos.musica.partitura import componer_escena
from tubos.proyecto.archivo import proyecto_danado
from tubos.proyecto.formato import DatosProyecto
from tubos.servidor import Medios
from tubos.trabajos.contexto import ContextoTrabajo


def montar_proyecto(
    contexto: ContextoTrabajo,
    medios: Medios,
    almacen: AlmacenAudio,
    datos: DatosProyecto,
    original: Path,
    archivo: Destino | None,
) -> ProyectoAbierto:
    """Se queda con `original`. Sale lo mismo que había al guardar, con el tono ya cambiado."""
    contenido = datos.contenido
    nombre = Path(archivo.ruta).name if archivo else datos.cancion.nombre
    try:
        cancion = importar_audio(contexto, medios, original)
    except ErrorTubos as fallo:
        if fallo.codigo not in ("audio_danado", "audio_no_reconocido"):
            raise
        raise proyecto_danado(nombre, "no se puede leer su canción") from fallo
    cancion = cancion.model_copy(update={"nombre": datos.cancion.nombre})
    almacen.guardar_cancion(cancion, original)
    tono = contenido.tono
    transporte = None
    if tono:
        transporte = transportar_audio(
            contexto, almacen, cancion.audio, tono.semitonos, tono.variante
        )
    try:
        escena = componer_escena(
            contenido.titulo,
            crear_tubos(contenido.instrumento.tubos),
            contenido.partitura,
            cancion.duracion,
            tono.semitonos if tono and tono.se_oye else 0,
        )
    except (ValueError, ArithmeticError, ErrorTubos) as fallo:
        raise proyecto_danado(nombre, "su ritmo o sus notas no son correctos") from fallo
    onda = crear_onda(contexto, medios, medios.buscar(cancion.audio))
    return ProyectoAbierto(
        proyecto=Proyecto(cancion=cancion, onda=onda, partitura=contenido.partitura, escena=escena),
        contenido=contenido,
        transporte=transporte,
        archivo=archivo,
    )
