"""Guardar y abrir proyectos, y la copia automática."""

import io
import json
import os
import signal
import subprocess
import sys
import textwrap
import time
import wave
import zipfile
from pathlib import Path

import numpy as np
import pytest
from imagenes_de_prueba import crear_imagen
from tubos.api.puente import Puente
from tubos.audio.origenes import Origenes
from tubos.exportacion.destinos import Destinos
from tubos.proyecto import Cierre, Copias, archivo, formato
from tubos.rutas import ES_WINDOWS
from tubos.servidor import Medios, RegistroArchivos, ServidorLocal
from tubos.trabajos import GestorTrabajos

RITMO = {
    "negras_por_minuto": 97.3,
    "numerador": 3,
    "denominador": 4,
    "compas_1": 0.4123456789,
    "margen": 0.0001,
}
CONTENIDO = {
    "titulo": "Mi canción ñ",
    "partitura": {
        "ritmo": RITMO,
        "notas": [
            {"tick": tick, "duracion": 240, "midi": midi}
            for tick, midi in ((-120, 60), (0, 58), (480, 62), (1000, 61))
        ],
    },
    "tono": {"semitonos": 2, "variante": "r2", "se_oye": True},
    "tubos": [{"midi": 60, "nombre": "C", "color": None}],
    "ajustes": {"anticipacion": 2.25, "fondo": "blanco"},
    "instrumento": {"tubos": [58, 60, 61, 64]},
    "imagen": None,
}


class Aplicacion:
    """El backend entero, sin interfaz. Dos con la misma carpeta son dos ventanas."""

    def __init__(self, carpeta, nombre="una"):
        self.elegidas = []
        self.archivos = RegistroArchivos()
        self.servidor = ServidorLocal(self.archivos)
        self.gestor = GestorTrabajos(carpeta / nombre)
        self.medios = Medios(carpeta / nombre / "medios", self.archivos, self.servidor)
        origenes = Origenes(lambda _: self.elegidas.pop(0))
        self.puente = Puente(
            self.gestor,
            self.medios,
            Destinos(lambda *_: self.elegidas.pop(0)),
            origenes,
            origenes,
            origenes,
            origenes,
            Copias(carpeta / "copias"),
            Cierre(lambda: None, lambda: None),
        )

    def pedir(self, funcion, *argumentos):
        """Llama al puente. Si empieza un trabajo, espera y devuelve su resultado."""
        respuesta = getattr(self.puente, funcion)(*argumentos)
        if respuesta["error"]:
            return respuesta["error"]
        datos = respuesta["datos"]
        if "job_id" not in datos:
            return datos
        fin = time.monotonic() + 60
        while (trabajo := self.gestor.consultar(datos["job_id"])).estado in (
            "pendiente",
            "en_curso",
        ):
            assert time.monotonic() < fin
            time.sleep(0.01)
        return trabajo.error.model_dump() if trabajo.error else trabajo.resultado

    def importar(self, ruta):
        self.elegidas.append(ruta)
        elegida = self.pedir("elegir_cancion")["cancion"]
        return self.pedir("importar_cancion", elegida["id"], {"numerador": 4, "denominador": 4})

    def abrir(self, ruta):
        self.elegidas.append(ruta)
        return self.pedir("abrir_proyecto")

    def guardar(self, audio, ruta, contenido=CONTENIDO):
        self.elegidas.append(ruta)
        destino = self.pedir("elegir_archivo_proyecto", "x")["destino"]
        return self.pedir("guardar_proyecto", audio, destino["id"], contenido)

    def cerrar(self):
        self.gestor.cerrar()
        self.puente._cerrar()


@pytest.fixture
def abrir_ventana(tmp_path):
    abiertas = []

    def hacerlo():
        abiertas.append(Aplicacion(tmp_path, f"ventana-{len(abiertas)}"))
        return abiertas[-1]

    yield hacerlo
    for ventana in abiertas:
        ventana.cerrar()


@pytest.fixture
def app(abrir_ventana):
    return abrir_ventana()


@pytest.fixture
def cancion(tmp_path):
    ruta = tmp_path / "¡Qué niño!.wav"
    t = np.arange(44_100 * 4) / 44_100
    with wave.open(str(ruta), "wb") as salida:
        salida.setnchannels(1)
        salida.setsampwidth(2)
        salida.setframerate(44_100)
        salida.writeframes((8000 * np.sin(2 * np.pi * 300 * t)).astype("<i2").tobytes())
    return ruta


@pytest.fixture
def guardado(app, cancion, tmp_path):
    proyecto = app.importar(cancion)
    ruta = tmp_path / "Mío.tubos"
    assert app.guardar(proyecto["cancion"]["audio"], ruta)["ruta"] == str(ruta)
    return ruta


def _componer(app, proyecto, contenido):
    semitonos = contenido["tono"]["semitonos"] if contenido["tono"]["se_oye"] else 0
    duracion = proyecto["cancion"]["duracion"]
    return app.pedir(
        "componer_escena",
        contenido["titulo"],
        duracion,
        contenido["partitura"],
        semitonos,
        contenido["instrumento"],
    )


@pytest.mark.parametrize("se_oye", [True, False])
def test_al_abrir_lo_guardado_todo_es_identico(app, abrir_ventana, cancion, tmp_path, se_oye):
    contenido = CONTENIDO | {"tono": CONTENIDO["tono"] | {"se_oye": se_oye}}
    proyecto = app.importar(cancion)
    antes = _componer(app, proyecto, contenido)
    assert len(antes["golpes"]) == (2 if se_oye else 3)
    audio = proyecto["cancion"]["audio"]
    transportada = app.pedir("transportar_cancion", audio, 2, "r2")
    original = cancion.read_bytes()
    # El usuario quita la canción de su sitio: el proyecto no la necesita.
    cancion.unlink()
    ruta = tmp_path / "Mío.tubos"
    app.guardar(audio, ruta, contenido)
    with zipfile.ZipFile(ruta) as paquete:
        assert paquete.read("cancion.wav") == original

    otra = abrir_ventana()
    abierto = otra.abrir(ruta)
    assert abierto["contenido"] == contenido
    assert abierto["proyecto"]["escena"] == antes
    assert abierto["proyecto"]["cancion"]["nombre"] == "¡Qué niño!"
    assert abierto["archivo"]["ruta"] == str(ruta)
    for nueva, vieja in (
        (abierto["proyecto"]["cancion"], proyecto["cancion"]),
        (abierto["transporte"], transportada),
    ):
        leidas = [
            v.medios.buscar(d["audio"]).read_bytes() for v, d in ((otra, nueva), (app, vieja))
        ]
        assert leidas[0] == leidas[1]
    # Se puede volver a guardar en el mismo sitio, y sale el mismo archivo.
    contenidos = ruta.read_bytes()
    otra.pedir(
        "guardar_proyecto",
        abierto["proyecto"]["cancion"]["audio"],
        abierto["archivo"]["id"],
        abierto["contenido"],
    )
    assert ruta.read_bytes() == contenidos


def test_la_demostracion_tambien_se_guarda_igual(app, tmp_path):
    proyecto = app.pedir("preparar_demostracion")
    contenido = CONTENIDO | {
        "titulo": proyecto["escena"]["titulo"],
        "partitura": proyecto["partitura"],
        "tono": None,
        "instrumento": {"tubos": [tubo["midi"] for tubo in proyecto["escena"]["tubos"]]},
    }
    app.guardar(proyecto["cancion"]["audio"], tmp_path / "Himno.tubos", contenido)
    abierto = app.abrir(tmp_path / "Himno.tubos")
    assert abierto["proyecto"]["escena"] == proyecto["escena"]
    assert abierto["transporte"] is None


@pytest.mark.parametrize("fallo", ["disco_lleno", "cancion_cambiada", "cancelado"])
def test_si_falla_el_guardado_el_anterior_sigue_entero(app, guardado, monkeypatch, fallo):
    antes, vecinos = guardado.read_bytes(), sorted(guardado.parent.iterdir())
    audio = app.importar(guardado.with_name("¡Qué niño!.wav"))["cancion"]["audio"]
    if fallo == "cancion_cambiada":
        with app.puente._almacen.usar_original(audio) as (_, original):
            original.write_bytes(b"otra cosa")
    elif fallo == "disco_lleno":

        def sin_espacio(*_):
            raise OSError(28, "No space left on device")

        monkeypatch.setattr(archivo.os, "fsync", sin_espacio)
    else:
        original = archivo.copiar_cancion

        def cancelar(contexto, *resto):
            contexto._cancelado.set()
            original(contexto, *resto)

        monkeypatch.setattr(archivo, "copiar_cancion", cancelar)
    resultado = app.guardar(audio, guardado)
    if fallo == "cancelado":
        assert resultado is None
    else:
        assert resultado["codigo"] == "proyecto_no_guardado"
    assert guardado.read_bytes() == antes
    assert sorted(guardado.parent.iterdir()) == vecinos


def _rehacer(ruta, cambiar=lambda datos: None, cancion=True, compresion=zipfile.ZIP_STORED, **mas):
    """Escribe otra vez el proyecto con algo cambiado."""
    with zipfile.ZipFile(ruta) as paquete:
        datos, audio = json.loads(paquete.read("proyecto.json")), paquete.read("cancion.wav")
    datos = cambiar(datos) or datos
    with zipfile.ZipFile(ruta, "w", compresion) as paquete:
        paquete.writestr("proyecto.json", json.dumps(datos))
        if cancion:
            paquete.writestr(datos["cancion"]["archivo"], audio)
        for nombre, contenido in mas.items():
            paquete.writestr(nombre, contenido)


def _poner(*camino_y_valor):
    *camino, ultimo, valor = camino_y_valor

    def cambiar(datos):
        for clave in camino:
            datos = datos[clave]
        datos[ultimo] = valor

    return cambiar


@pytest.mark.parametrize(
    ("estropear", "codigo"),
    [
        (lambda r: r.write_bytes(b"hola"), "no_es_un_proyecto"),
        (lambda r: r.write_bytes(b""), "no_es_un_proyecto"),
        (lambda r: zipfile.ZipFile(r, "w").close(), "no_es_un_proyecto"),
        (lambda r: _rehacer(r, _poner("formato", "otro")), "no_es_un_proyecto"),
        (lambda r: _rehacer(r, lambda _: {"cancion": {"archivo": "a"}}),
         "no_es_un_proyecto"),
        (lambda r: r.write_bytes(r.read_bytes()[:-100]), "proyecto_danado"),
        (lambda r: r.write_bytes(r.read_bytes().replace(b"\x00\x10", b"\x01\x10", 1)),
         "proyecto_danado"),
        (lambda r: _rehacer(r, _poner("version", 4)), "proyecto_mas_nuevo"),
        (lambda r: _rehacer(r, _poner("version", "1")), "proyecto_danado"),
        (lambda r: _rehacer(r, cancion=False), "proyecto_danado"),
        (lambda r: _rehacer(r, _poner("cancion", "sha256", "0" * 64)), "proyecto_danado"),
        (lambda r: _rehacer(r, _poner("cancion", "archivo", "proyecto.json"), cancion=False),
         "proyecto_danado"),
        (lambda r: _rehacer(r, _poner("contenido", "titulo", 7)), "proyecto_danado"),
        (lambda r: _rehacer(r, _poner("contenido", "partitura", "ritmo", "denominador", 7)),
         "proyecto_danado"),
        (lambda r: _rehacer(r, _poner("contenido", "tono", "semitonos", 50)), "proyecto_danado"),
        (lambda r: _rehacer(r, compresion=zipfile.ZIP_LZMA), "proyecto_danado"),
        (lambda r: r.unlink(), "proyecto_sin_acceso"),
    ],
)  # fmt: skip
def test_un_archivo_que_no_vale_se_explica_y_no_cambia(app, guardado, estropear, codigo):
    estropear(guardado)
    antes = guardado.read_bytes() if guardado.is_file() else None
    error = app.abrir(guardado)
    assert error.get("codigo") == codigo, error
    assert "Mío.tubos" in error["mensaje"] or codigo == "proyecto_mas_nuevo"
    assert error["solucion"]
    if antes is not None:
        assert guardado.read_bytes() == antes
    # No queda nada a medias.
    assert [r.name for r in (guardado.parent / "ventana-0").iterdir()] == ["medios"]


def test_un_proyecto_de_la_version_1_se_abre_con_los_ocho_tubos(app, guardado):
    def a_la_version_1(datos):
        datos["version"] = 1
        del datos["contenido"]["instrumento"], datos["contenido"]["imagen"]

    _rehacer(guardado, a_la_version_1)
    abierto = app.abrir(guardado)
    ocho = [60, 62, 64, 65, 67, 69, 71, 72]
    assert abierto["contenido"]["instrumento"]["tubos"] == ocho
    assert [tubo["midi"] for tubo in abierto["proyecto"]["escena"]["tubos"]] == ocho


def test_un_proyecto_de_la_version_2_se_abre_sin_imagen(app, guardado):
    def a_la_version_2(datos):
        datos["version"] = 2
        del datos["contenido"]["imagen"]

    _rehacer(guardado, a_la_version_2)
    abierto = app.abrir(guardado)
    assert abierto["contenido"] == CONTENIDO
    assert (abierto["imagen"], abierto["aviso"]) == (None, None)


def _elegir_imagen(app, carpeta, nombre="detalle"):
    """Lo que la interfaz guarda de la imagen, y su dirección. El original se borra."""
    ruta = carpeta / f"{nombre}.jpg"
    crear_imagen(nombre, 640, 480).save(ruta)
    app.elegidas.append(ruta)
    imagen = app.pedir("elegir_imagen")
    ruta.unlink()
    return {"id": imagen["id"], "nombre": ruta.name, "velo": 0.35}, imagen["direccion"]


def _bytes(app, direccion):
    return app.medios.buscar(direccion).read_bytes()


def _con_imagen(imagen):
    return CONTENIDO | {"imagen": imagen}


@pytest.fixture
def con_imagen(app, cancion, tmp_path):
    audio = app.importar(cancion)["cancion"]["audio"]
    imagen, direccion = _elegir_imagen(app, tmp_path)
    ruta = tmp_path / "Mío.tubos"
    assert app.guardar(audio, ruta, _con_imagen(imagen))["ruta"] == str(ruta)
    return ruta, imagen, _bytes(app, direccion)


def test_la_imagen_vuelve_identica_aunque_ya_no_exista_el_original(abrir_ventana, con_imagen):
    ruta, imagen, preparada = con_imagen
    with zipfile.ZipFile(ruta) as paquete:
        assert paquete.namelist() == ["proyecto.json", "cancion.wav", "imagen.png"]
        assert paquete.read("imagen.png") == preparada
    otra = abrir_ventana()
    abierto = otra.abrir(ruta)
    assert abierto["contenido"] == _con_imagen(imagen)
    assert abierto["aviso"] is None
    assert (abierto["imagen"]["id"], abierto["imagen"]["nombre"]) == (imagen["id"], "detalle.jpg")
    assert _bytes(otra, abierto["imagen"]["direccion"]) == preparada
    # Al guardarlo otra vez sale el mismo archivo, y sin la imagen, no la lleva.
    antes = ruta.read_bytes()
    audio, sitio = abierto["proyecto"]["cancion"]["audio"], abierto["archivo"]["id"]
    otra.pedir("guardar_proyecto", audio, sitio, abierto["contenido"])
    assert ruta.read_bytes() == antes
    otra.pedir("guardar_proyecto", audio, sitio, CONTENIDO)
    with zipfile.ZipFile(ruta) as paquete:
        assert paquete.namelist() == ["proyecto.json", "cancion.wav"]


def _png(nombre):
    salida = io.BytesIO()
    crear_imagen(nombre, 640, 360).save(salida, "PNG")
    return salida.getvalue()


@pytest.mark.parametrize(
    "puesta",
    [None, b"", b"esto no es una imagen", _png("clara"), "cortada", "enorme"],
    ids=["ausente", "vacia", "falsa", "otra", "cortada", "enorme"],
)
def test_sin_su_imagen_se_abre_lo_demas_y_se_explica(app, con_imagen, monkeypatch, puesta):
    ruta, _, preparada = con_imagen
    if puesta == "cortada":
        puesta = preparada[:-500]
    elif puesta == "enorme":
        puesta = preparada
        monkeypatch.setattr(archivo, "PREPARADA_MAXIMA", 1000)
    _rehacer(ruta, **({} if puesta is None else {"imagen.png": puesta}))
    antes = ruta.read_bytes()
    abierto = app.abrir(ruta)
    assert abierto["contenido"] == CONTENIDO
    assert len(abierto["contenido"]["partitura"]["notas"]) == 4
    assert abierto["imagen"] is None
    assert abierto["aviso"]["codigo"] == "imagen_del_proyecto_danada"
    assert "Mío.tubos" in abierto["aviso"]["mensaje"]
    assert "detalle.jpg" in abierto["aviso"]["mensaje"]
    assert ruta.read_bytes() == antes


def test_la_interfaz_solo_puede_guardar_imagenes_ya_preparadas(app, cancion, tmp_path):
    audio = app.importar(cancion)["cancion"]["audio"]
    imagen = {"id": "0" * 64, "nombre": "x.png", "velo": 0.5}
    error = app.guardar(audio, tmp_path / "Otro.tubos", _con_imagen(imagen))
    assert error["codigo"] == "imagen_no_disponible"
    assert not (tmp_path / "Otro.tubos").exists()
    for cambio in ({"id": "../../x"}, {"velo": 1.5}, {"velo": float("nan")}):
        error = app.guardar(audio, tmp_path / "Otro.tubos", _con_imagen(imagen | cambio))
        assert error["codigo"], error


def test_unos_datos_enormes_no_se_leen_enteros(app, guardado, monkeypatch):
    monkeypatch.setattr(archivo, "DATOS_MAXIMOS", 100_000)
    # Un millón de ceros ocupa mil bytes en el ZIP.
    _rehacer(guardado, _poner("contenido", "titulo", "0" * 1_000_000), compresion=8)
    assert "ocupan demasiado" in app.abrir(guardado)["mensaje"]
    monkeypatch.undo()
    monkeypatch.setattr(archivo, "CANCION_MAXIMA", 100_000)
    _rehacer(guardado, _poner("contenido", "titulo", "x"), compresion=8)
    assert "ocupa demasiado" in app.abrir(guardado)["mensaje"]


@pytest.mark.parametrize("nombre", ["../../fuera.wav", "/tmp/fuera.wav", "C:\\fuera.wav"])
def test_nunca_se_escribe_fuera_de_la_carpeta(app, guardado, tmp_path, nombre):
    def dentro():
        return {r for r in tmp_path.rglob("*") if r.parent.name != "medios"}

    _rehacer(guardado, _poner("cancion", "archivo", nombre), **{"../otro.txt": "x"})
    antes = dentro()
    abierto = app.abrir(guardado)
    if ES_WINDOWS and "\\" in nombre:
        # Ahí, `zipfile` cambia la barra del nombre y no encuentra la canción.
        assert abierto["codigo"] == "proyecto_danado"
    else:
        assert "contenido" in abierto
    assert dentro() == antes
    assert not Path("/tmp/fuera.wav").exists()


def test_solo_se_guarda_donde_ha_elegido_el_usuario(app, cancion, tmp_path):
    audio = app.importar(cancion)["cancion"]["audio"]
    for inventado in ("", str(tmp_path / "x.tubos")):
        error = app.pedir("guardar_proyecto", audio, inventado, CONTENIDO)
        assert error["codigo"] == "proyecto_desconocido"
    app.elegidas.append(None)
    assert app.pedir("elegir_archivo_proyecto", "x") == {"destino": None}


def _copiar(app, audio, titulo, archivo_="", imagen=None):
    contenido = CONTENIDO | {"titulo": titulo, "tono": None, "imagen": imagen}
    assert app.pedir("anunciar_cambios", True) == {}
    assert app.pedir("guardar_copia", audio, archivo_, contenido) == {}
    return contenido


def _morir(app):
    """Como si el proceso terminara de golpe: el sistema suelta lo que tenía reservado."""
    app.puente._proyectos.cerrar()


def test_la_copia_se_recupera_si_se_cerro_mal(app, abrir_ventana, guardado):
    abierto = app.abrir(guardado)
    audio = abierto["proyecto"]["cancion"]["audio"]
    _copiar(app, audio, "Antes")
    contenido = _copiar(app, audio, "Último", abierto["archivo"]["id"])
    # Mientras la primera sigue abierta, su copia no se ofrece.
    otra = abrir_ventana()
    assert otra.pedir("buscar_copia") == {"copia": None}
    _morir(app)
    copia = otra.pedir("buscar_copia")["copia"]
    assert copia["titulo"] == "Último"
    assert copia["ruta"] == str(guardado)
    assert abs(copia["fecha"] - time.time()) < 60
    # Una tercera ventana no puede quitársela.
    assert abrir_ventana().pedir("buscar_copia") == {"copia": None}
    recuperado = otra.pedir("recuperar_copia")
    assert recuperado["contenido"] == contenido
    assert recuperado["archivo"]["ruta"] == str(guardado)
    otra.pedir("descartar_copia")
    assert otra.pedir("buscar_copia") == {"copia": None}
    assert list((guardado.parent / "copias").iterdir()) == []


@pytest.mark.parametrize("final", ["guardar", "no_guardar", "insistir"])
def test_al_cerrar_bien_solo_queda_lo_que_nadie_ha_descartado(app, cancion, tmp_path, final):
    _copiar(app, app.importar(cancion)["cancion"]["audio"], "Una")
    if final == "guardar":
        app.pedir("anunciar_cambios", False)
    elif final == "no_guardar":
        app.pedir("cerrar_ventana")
    app.puente._cerrar()
    quedan = list((tmp_path / "copias").glob("copia-*/copia.json"))
    assert len(quedan) == (1 if final == "insistir" else 0)


def test_la_copia_solo_conserva_la_ultima_cancion(app, cancion, tmp_path):
    _copiar(app, app.importar(cancion)["cancion"]["audio"], "Una")
    otra = tmp_path / "otra.wav"
    otra.write_bytes(cancion.read_bytes()[:-2] + b"\x01\x02")
    _copiar(app, app.importar(otra)["cancion"]["audio"], "Otra")
    [carpeta] = (tmp_path / "copias").iterdir()
    assert len(list(carpeta.glob("*.wav"))) == 1
    _morir(app)
    assert app.pedir("buscar_copia")["copia"]["titulo"] == "Otra"


def test_la_copia_recupera_la_imagen_y_solo_conserva_la_ultima(
    app, abrir_ventana, cancion, tmp_path
):
    audio = app.importar(cancion)["cancion"]["audio"]
    _copiar(app, audio, "Una", imagen=_elegir_imagen(app, tmp_path, "clara")[0])
    imagen, direccion = _elegir_imagen(app, tmp_path)
    contenido = _copiar(app, audio, "Una", imagen=imagen)
    preparada = _bytes(app, direccion)
    [carpeta] = (tmp_path / "copias").iterdir()
    assert [ruta.read_bytes() for ruta in carpeta.glob("*.png")] == [preparada]
    _morir(app)
    otra = abrir_ventana()
    assert otra.pedir("buscar_copia")["copia"]["titulo"] == "Una"
    recuperado = otra.pedir("recuperar_copia")
    assert recuperado["contenido"] == contenido
    assert _bytes(otra, recuperado["imagen"]["direccion"]) == preparada


@pytest.mark.parametrize("fallo", ["borrada", "cambiada"])
def test_una_copia_sin_su_imagen_se_recupera_sin_ella(app, abrir_ventana, cancion, tmp_path, fallo):
    audio = app.importar(cancion)["cancion"]["audio"]
    _copiar(app, audio, "Una", imagen=_elegir_imagen(app, tmp_path)[0])
    [ruta] = (tmp_path / "copias").glob("*/*.png")
    ruta.unlink() if fallo == "borrada" else ruta.write_bytes(b"otra cosa")
    _morir(app)
    otra = abrir_ventana()
    otra.pedir("buscar_copia")
    recuperado = otra.pedir("recuperar_copia")
    assert recuperado["contenido"] == CONTENIDO | {"titulo": "Una", "tono": None}
    assert recuperado["aviso"]["codigo"] == "imagen_del_proyecto_danada"


def test_una_copia_estropeada_no_molesta(app, tmp_path):
    copias = tmp_path / "copias"
    for nombre, texto in (("a", "{"), ("b", "[]"), ("c", '{"archivo": null, "datos": {}}')):
        (copias / f"copia-{nombre}").mkdir(parents=True)
        (copias / f"copia-{nombre}" / "copia.json").write_text(texto)
    # A esta no le dio tiempo a terminar: no hay nada que recuperar.
    (copias / "copia-d").mkdir()
    assert app.pedir("buscar_copia") == {"copia": None}
    assert not (copias / "copia-d").exists()


def test_si_se_termina_el_proceso_a_la_fuerza_queda_la_copia(tmp_path, cancion, app):
    codigo = textwrap.dedent("""
        import json, sys, time
        from pathlib import Path
        sys.path[:0] = json.loads(sys.argv[1])
        from test_proyecto import Aplicacion, _copiar
        app = Aplicacion(Path(sys.argv[2]), "otra")
        audio = app.importar(Path(sys.argv[3]))["cancion"]["audio"]
        _copiar(app, audio, "A la fuerza")
        print("lista", flush=True)
        time.sleep(60)
    """)
    rutas = json.dumps(sys.path)
    orden = [sys.executable, "-c", codigo, rutas, str(tmp_path), str(cancion)]
    with subprocess.Popen(orden, stdout=subprocess.PIPE, text=True) as proceso:
        assert proceso.stdout.readline().strip() == "lista"
        assert app.pedir("buscar_copia") == {"copia": None}
        proceso.kill() if ES_WINDOWS else os.kill(proceso.pid, signal.SIGKILL)
    # En Windows se ha terminado el lanzador del entorno, y Python tarda un poco más en cerrarse.
    fin = time.monotonic() + 10
    while (copia := app.pedir("buscar_copia")["copia"]) is None:
        assert time.monotonic() < fin
        time.sleep(0.1)
    assert copia["titulo"] == "A la fuerza"
    assert app.pedir("recuperar_copia")["proyecto"]["cancion"]["nombre"] == "¡Qué niño!"


def test_al_cerrar_se_pregunta_una_vez_y_si_se_insiste_se_cierra(monkeypatch):
    preguntas, cierres = [], []
    ahora = [100.0]
    monkeypatch.setattr("tubos.proyecto.cierre.time.monotonic", lambda: ahora[0])
    cierre = Cierre(lambda: preguntas.append(1), lambda: cierres.append(1))
    assert cierre.al_cerrar()
    cierre.anunciar(True)
    # Un doble clic en la X no se salta la pregunta.
    assert [cierre.al_cerrar(), cierre.al_cerrar()] == [False, False]
    time.sleep(0.1)
    assert preguntas == [1]
    # Al decir que no se cierre, la siguiente vez se vuelve a preguntar.
    cierre.anunciar(True)
    assert not cierre.al_cerrar()
    ahora[0] += 3
    assert cierre.al_cerrar()
    assert cierre.sin_guardar
    cierre.permitir()
    time.sleep(0.3)
    assert cierres == [1]
    assert cierre.al_cerrar()
    assert not cierre.sin_guardar


def test_el_formato_no_cambia_sin_querer(guardado):
    """Si falla, un proyecto guardado con otra versión puede no abrirse: mira `formato.py`."""
    with zipfile.ZipFile(guardado) as paquete:
        assert paquete.namelist() == ["proyecto.json", "cancion.wav"]
        datos = json.loads(paquete.read("proyecto.json"))
    assert datos.pop("cancion").keys() == {"nombre", "archivo", "sha256"}
    assert datos == {"formato": "tubos-al-compas", "version": 3, "contenido": CONTENIDO}
    assert formato.VERSION == 3


def test_la_copia_de_la_anterior_no_quita_la_recien_abierta(app, cancion):
    anterior = app.importar(cancion)["cancion"]["audio"]
    nueva = app.pedir("preparar_demostracion")["cancion"]["audio"]
    _copiar(app, anterior, "Anterior")
    almacen = app.puente._almacen
    almacen._limite = 1
    almacen._hacer_sitio()
    assert list(almacen._guardados) == [nueva]
