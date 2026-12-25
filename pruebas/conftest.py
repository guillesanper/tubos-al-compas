import pytest
from tubos.api.puente import Puente
from tubos.audio.origenes import Origenes
from tubos.exportacion.destinos import Destinos
from tubos.servidor import Medios, RegistroArchivos, ServidorLocal
from tubos.trabajos import GestorTrabajos


@pytest.fixture
def elegidas():
    """Lo que elige el usuario cada vez que se le pregunta por una canción."""
    return []


@pytest.fixture
def puente(tmp_path, elegidas):
    archivos = RegistroArchivos()
    servidor = ServidorLocal(archivos)
    servidor.iniciar()
    gestor = GestorTrabajos(tmp_path / "temporales")
    medios = Medios(tmp_path / "temporales" / "medios", archivos, servidor)
    destinos = Destinos(lambda carpeta, nombre: tmp_path / nombre)
    yield Puente(gestor, medios, destinos, Origenes(lambda carpeta: elegidas.pop(0)))
    gestor.cerrar()
    servidor.detener()
