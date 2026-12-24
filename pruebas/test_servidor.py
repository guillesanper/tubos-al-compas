import http.client
from urllib.parse import urlsplit

import pytest
from tubos.servidor import RegistroArchivos, ServidorLocal

CONTENIDO = bytes(range(256)) * 4096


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
def audio(tmp_path):
    ruta = tmp_path / "canción.wav"
    ruta.write_bytes(CONTENIDO)
    return ruta


def pedir(servidor, camino, metodo="GET", **cabeceras):
    conexion = http.client.HTTPConnection("127.0.0.1", servidor.puerto, timeout=5)
    try:
        conexion.request(metodo, camino, headers=cabeceras)
        respuesta = conexion.getresponse()
        return respuesta, respuesta.read()
    finally:
        conexion.close()


def camino(servidor, direccion):
    return urlsplit(servidor.url(direccion)).path


def test_entrega_un_archivo_registrado(servidor, archivos, audio):
    respuesta, cuerpo = pedir(servidor, camino(servidor, archivos.registrar(audio)))
    assert respuesta.status == 200
    assert respuesta.headers["Content-Type"] == "audio/wav"
    assert respuesta.headers["Accept-Ranges"] == "bytes"
    assert cuerpo == CONTENIDO


def test_entrega_un_rango(servidor, archivos, audio):
    direccion = camino(servidor, archivos.registrar(audio))
    respuesta, cuerpo = pedir(servidor, direccion, Range="bytes=1000-1999")
    assert respuesta.status == 206
    assert respuesta.headers["Content-Range"] == f"bytes 1000-1999/{len(CONTENIDO)}"
    assert cuerpo == CONTENIDO[1000:2000]


def test_rechaza_un_rango_imposible(servidor, archivos, audio):
    direccion = camino(servidor, archivos.registrar(audio))
    respuesta, _ = pedir(servidor, direccion, Range=f"bytes={len(CONTENIDO)}-")
    assert respuesta.status == 416
    assert respuesta.headers["Content-Range"] == f"bytes */{len(CONTENIDO)}"


def test_head_no_envia_cuerpo(servidor, archivos, audio):
    respuesta, cuerpo = pedir(servidor, camino(servidor, archivos.registrar(audio)), "HEAD")
    assert respuesta.status == 200
    assert respuesta.headers["Content-Length"] == str(len(CONTENIDO))
    assert cuerpo == b""


@pytest.mark.parametrize("clave", ["", "clave-falsa/", "cl%C3%A1ve/"])
def test_rechaza_sin_la_clave_correcta(servidor, archivos, audio, clave):
    respuesta, cuerpo = pedir(servidor, f"/{clave}{archivos.registrar(audio)}")
    assert respuesta.status == 403
    assert CONTENIDO[:100] not in cuerpo


@pytest.mark.parametrize("host", ["ejemplo.com", "localhost", "127.0.0.1", "127.0.0.1:1"])
def test_rechaza_otro_host(servidor, archivos, audio, host):
    respuesta, _ = pedir(servidor, camino(servidor, archivos.registrar(audio)), Host=host)
    assert respuesta.status == 403


def test_rechaza_lo_no_registrado(servidor, archivos, tmp_path):
    carpeta = tmp_path / "web"
    carpeta.mkdir()
    (carpeta / "index.html").write_text("hola", encoding="utf-8")
    (tmp_path / "secreto.txt").write_text("secreto", encoding="utf-8")
    archivos.registrar_carpeta("app", carpeta)
    (carpeta / "posterior.txt").write_text("secreto", encoding="utf-8")

    assert pedir(servidor, camino(servidor, "app/index.html"))[1] == b"hola"
    for direccion in [
        "app/../secreto.txt",
        "app/%2e%2e/secreto.txt",
        "app/..%5csecreto.txt",
        "app/posterior.txt",
        "app/",
        str(tmp_path / "secreto.txt"),
    ]:
        respuesta, cuerpo = pedir(servidor, camino(servidor, direccion))
        assert respuesta.status == 404, direccion
        assert b"secreto" not in cuerpo


def test_un_archivo_retirado_o_borrado_deja_de_estar(servidor, archivos, audio):
    retirado = archivos.registrar(audio)
    archivos.retirar(retirado)
    assert pedir(servidor, camino(servidor, retirado))[0].status == 404
    borrado = archivos.registrar(audio)
    audio.unlink()
    assert pedir(servidor, camino(servidor, borrado))[0].status == 404


def test_no_admite_otros_metodos(servidor, archivos, audio):
    respuesta, _ = pedir(servidor, camino(servidor, archivos.registrar(audio)), "POST")
    assert respuesta.status == 501


def test_cada_sesion_tiene_su_clave(servidor):
    otro = ServidorLocal(RegistroArchivos())
    try:
        assert otro.url("").split("/")[3] != servidor.url("").split("/")[3]
    finally:
        otro.detener()
