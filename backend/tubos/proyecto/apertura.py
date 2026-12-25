"""De los datos de un proyecto y su canción a lo que se ve y se oye."""

from pathlib import Path

from tubos.audio.almacen import AlmacenAudio
from tubos.audio.importacion import importar_audio
from tubos.audio.onda import crear_onda
from tubos.audio.transporte import transportar_audio
from tubos.contratos import Destino, ErrorApi, ImagenFondo, Proyecto, ProyectoAbierto
from tubos.errores import ErrorTubos
from tubos.imagen import AlmacenImagenes
from tubos.imagen.preparacion import ImagenNoValida
from tubos.instrumentos.tubos import crear_tubos
from tubos.musica.partitura import componer_escena
from tubos.proyecto.archivo import ProyectoLeido, proyecto_danado
from tubos.servidor import Medios
from tubos.trabajos.contexto import ContextoTrabajo


def montar_proyecto(
    contexto: ContextoTrabajo,
    medios: Medios,
    almacen: AlmacenAudio,
    imagenes: AlmacenImagenes,
    leido: ProyectoLeido,
    archivo: Destino | None,
) -> ProyectoAbierto:
    """Se queda con la canción. Sale lo mismo que había al guardar, con el tono ya cambiado."""
    datos, original = leido.datos, leido.original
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
    imagen, aviso = _recuperar_imagen(contexto, imagenes, leido, nombre)
    if aviso:
        contenido = contenido.model_copy(update={"imagen": None})
    return ProyectoAbierto(
        proyecto=Proyecto(cancion=cancion, onda=onda, partitura=contenido.partitura, escena=escena),
        contenido=contenido,
        transporte=transporte,
        imagen=imagen,
        aviso=aviso,
        archivo=archivo,
    )


def _recuperar_imagen(
    contexto: ContextoTrabajo, imagenes: AlmacenImagenes, leido: ProyectoLeido, nombre: str
) -> tuple[ImagenFondo | None, ErrorApi | None]:
    """Sin la imagen se pierde poco: se avisa y se abre lo demás."""
    ficha = leido.datos.contenido.imagen
    if ficha is None:
        return None, None
    try:
        if leido.imagen is None:
            raise ImagenNoValida
        return imagenes.recuperar(contexto, leido.imagen, ficha), None
    except ImagenNoValida:
        return None, ErrorApi(
            codigo="imagen_del_proyecto_danada",
            mensaje=f"«{nombre}» se ha abierto sin su imagen de fondo, «{ficha.nombre}»: "
            "falta o está dañada.",
            solucion="La canción, las notas y lo demás están bien. Vuelve a elegir la imagen y "
            "guarda el proyecto.",
        )
