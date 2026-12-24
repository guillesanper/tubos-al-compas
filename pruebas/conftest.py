import pytest
from tubos.api.puente import Puente
from tubos.exportacion.destinos import Destinos
from tubos.servidor import Medios, RegistroArchivos, ServidorLocal
from tubos.trabajos import GestorTrabajos


@pytest.fixture
def puente(tmp_path):
    archivos = RegistroArchivos()
    servidor = ServidorLocal(archivos)
    servidor.iniciar()
    gestor = GestorTrabajos(tmp_path / "temporales")
    medios = Medios(tmp_path / "temporales" / "medios", archivos, servidor)
    yield Puente(gestor, medios, Destinos(lambda carpeta, nombre: tmp_path / nombre))
    gestor.cerrar()
    servidor.detener()
