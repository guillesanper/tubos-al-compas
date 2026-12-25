import http.client
from urllib.parse import urlsplit

import pytest
from tubos.errores import ErrorTubos
from tubos.servidor import Medios, RegistroArchivos, ServidorLocal


@pytest.fixture
def archivos():
    return RegistroArchivos()


@pytest.fixture
def servidor(archivos):
    servidor = ServidorLocal(archivos)
    servidor.iniciar()
    yield servidor
    servidor.detener()


@pytest.fixture
def medios(tmp_path, archivos, servidor):
    return Medios(tmp_path / "medios", archivos, servidor)


@pytest.fixture
def recepcion(medios):
    return medios.abrir_recepcion()


def pedir(direccion, metodo="PUT", cuerpo=None, **cabeceras):
    partes = urlsplit(direccion)
    conexion = http.client.HTTPConnection("127.0.0.1", partes.port, timeout=5)
    try:
        nombres = {nombre.replace("_", "-"): valor for nombre, valor in cabeceras.items()}
        conexion.request(metodo, partes.path, body=cuerpo, headers=nombres)
        respuesta = conexion.getresponse()
        respuesta.read()
        return respuesta.status
    finally:
        conexion.close()


def enviar(direccion, posicion, datos, **cabeceras):
    rango = f"bytes {posicion}-{posicion + len(datos) - 1}/*"
    return pedir(direccion, cuerpo=datos, Content_Range=rango, **cabeceras)


def test_recibe_por_trozos_y_corrige_lo_escrito(medios, recepcion):
    assert enviar(recepcion.direccion, 0, b"0000abcd") == 204
    assert enviar(recepcion.direccion, 8, b"efgh") == 204
    assert enviar(recepcion.direccion, 0, b"1234") == 204
    ruta = medios.completar_recepcion(recepcion.id, 12)
    assert ruta.suffix == ".mp4"
    assert ruta.read_bytes() == b"1234abcdefgh"
    # Ya no admite cambios ni se puede descartar desde fuera.
    assert enviar(recepcion.direccion, 0, b"x") == 404
    assert pedir(recepcion.direccion, "DELETE") == 404
    assert ruta.read_bytes() == b"1234abcdefgh"


def test_descartar_borra_lo_recibido(medios, recepcion, tmp_path):
    enviar(recepcion.direccion, 0, b"datos")
    assert pedir(recepcion.direccion, "DELETE") == 204
    assert list((tmp_path / "medios").iterdir()) == []
    assert enviar(recepcion.direccion, 0, b"datos") == 404
    assert list((tmp_path / "medios").iterdir()) == []
    with pytest.raises(ErrorTubos, match="disponible"):
        medios.completar_recepcion(recepcion.id, 5)


def test_un_video_incompleto_se_borra(medios, recepcion, tmp_path):
    enviar(recepcion.direccion, 0, b"datos")
    with pytest.raises(ErrorTubos) as fallo:
        medios.completar_recepcion(recepcion.id, 6)
    assert fallo.value.codigo == "video_incompleto"
    assert list((tmp_path / "medios").iterdir()) == []


def test_al_cerrar_se_borran_las_recepciones(medios, recepcion, tmp_path):
    enviar(recepcion.direccion, 0, b"datos")
    medios.descartar_recepciones()
    assert list((tmp_path / "medios").iterdir()) == []


@pytest.mark.parametrize("metodo", ["PUT", "DELETE"])
def test_escribir_exige_la_clave_y_el_host(medios, recepcion, servidor, metodo):
    enviar(recepcion.direccion, 0, b"datos")
    clave = urlsplit(recepcion.direccion).path.split("/")[1]
    otras = {"Content_Range": "bytes 0-4/*", "cuerpo": b"FALSO"} if metodo == "PUT" else {}
    for falsa in ("clave-falsa", ""):
        assert pedir(recepcion.direccion.replace(clave, falsa), metodo, **otras) == 403
    for host in ("ejemplo.com", "localhost", f"localhost:{servidor.puerto}", "127.0.0.1"):
        assert pedir(recepcion.direccion, metodo, Host=host, **otras) == 403
    assert medios.completar_recepcion(recepcion.id, 5).read_bytes() == b"datos"


def test_solo_se_escribe_en_una_recepcion(servidor, archivos, tmp_path):
    ruta = tmp_path / "canción.wav"
    ruta.write_bytes(b"audio")
    direccion = servidor.url(archivos.registrar(ruta))
    assert enviar(direccion, 0, b"FALSO") == 404
    assert pedir(direccion, "DELETE") == 404
    assert ruta.read_bytes() == b"audio"


def test_lo_que_se_recibe_no_se_puede_leer(recepcion):
    assert pedir(recepcion.direccion, "GET") == 404


def test_rechaza_los_trozos_mal_descritos(medios, recepcion):
    direccion = recepcion.direccion
    assert enviar(direccion, 1, b"hueco") == 409
    assert pedir(direccion, cuerpo=b"datos") == 400
    for rango in ("bytes 0-5/*", "bytes 4-0/*", "bytes 0-4/5", "bytes -5/*", "0-4"):
        assert pedir(direccion, cuerpo=b"datos", Content_Range=rango) == 400, rango
    # Solo las cabeceras: el servidor responde y cierra sin esperar a los datos.
    assert pedir(direccion, Transfer_Encoding="chunked", Content_Range="bytes 0-4/*") == 411
    assert pedir(direccion, Content_Length=str(17 * 1024**2), Content_Range="bytes 0-4/*") == 413
    assert medios.completar_recepcion(recepcion.id, 0).read_bytes() == b""


def test_un_trozo_cortado_no_se_escribe(medios, recepcion):
    partes = urlsplit(recepcion.direccion)
    conexion = http.client.HTTPConnection("127.0.0.1", partes.port, timeout=5)
    conexion.putrequest("PUT", partes.path)
    conexion.putheader("Content-Length", "10")
    conexion.putheader("Content-Range", "bytes 0-9/*")
    conexion.endheaders(b"medio")
    conexion.close()
    assert enviar(recepcion.direccion, 0, b"datos") == 204
    assert medios.completar_recepcion(recepcion.id, 5).read_bytes() == b"datos"
