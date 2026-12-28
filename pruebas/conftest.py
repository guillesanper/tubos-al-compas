import pytest
from tubos.api.puente import Puente
from tubos.audio.origenes import Origenes
from tubos.exportacion.destinos import Destinos
from tubos.proyecto import Cierre, Copias
from tubos.servidor import Medios, RegistroArchivos, ServidorLocal
from tubos.trabajos import GestorTrabajos


@pytest.fixture
def elegidas():
    """Lo que elige el usuario cada vez que se le pregunta por una canción."""
    return []


@pytest.fixture
def importar_por_puente(puente):
    """Elige una canción y empieza a importarla, como el formulario."""

    def importar():
        elegida = puente.elegir_cancion()["datos"]["cancion"]
        return puente.importar_cancion(elegida["id"], {"numerador": 4, "denominador": 4})

    return importar


@pytest.fixture
def puente(tmp_path, elegidas):
    archivos = RegistroArchivos()
    servidor = ServidorLocal(archivos)
    servidor.iniciar()
    gestor = GestorTrabajos(tmp_path / "temporales")
    medios = Medios(tmp_path / "temporales" / "medios", archivos, servidor)
    destinos = Destinos(lambda carpeta, nombre: tmp_path / nombre)
    origenes = Origenes(lambda carpeta: elegidas.pop(0))
    copias = Copias(tmp_path / "copias")
    cierre = Cierre(lambda: None, lambda: None)
    puente = Puente(
        gestor, medios, destinos, origenes, origenes, origenes, origenes, copias, cierre
    )
    yield puente
    gestor.cerrar()
    puente._cerrar()
    servidor.detener()
