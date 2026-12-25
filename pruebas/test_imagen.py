"""La imagen de fondo: qué se admite, cómo se prepara y que nada raro llega a la interfaz."""

import io
import struct
import threading
import time
import urllib.request
import zlib

import numpy as np
import pytest
from imagenes_de_prueba import crear_imagen
from PIL import Image, ImageCms
from tubos.errores import ErrorTubos
from tubos.imagen import preparacion
from tubos.imagen.preparacion import preparar_imagen
from tubos.trabajos.contexto import ContextoTrabajo, TrabajoCancelado


@pytest.fixture
def contexto(tmp_path):
    carpeta = tmp_path / "trabajo"
    carpeta.mkdir()
    return ContextoTrabajo(carpeta, threading.Event(), lambda *_: None)


def _guardar(ruta, imagen, **opciones):
    imagen.save(ruta, **opciones)
    return ruta


def _preparar(contexto, ruta):
    with Image.open(preparar_imagen(contexto, ruta).ruta) as imagen:
        imagen.load()
        return imagen


def _cuadrantes(ancho, alto):
    """Rojo, verde, azul y blanco, de izquierda a derecha y de arriba abajo."""
    datos = np.zeros((alto, ancho, 3), np.uint8)
    datos[: alto // 2, : ancho // 2] = (255, 0, 0)
    datos[: alto // 2, ancho // 2 :] = (0, 255, 0)
    datos[alto // 2 :, : ancho // 2] = (0, 0, 255)
    datos[alto // 2 :, ancho // 2 :] = 255
    return Image.fromarray(datos)


def _colores(imagen):
    """Lo que hay en el centro de cada cuadrante."""
    ancho, alto = imagen.size
    puntos = [(x, y) for y in (alto // 4, alto * 3 // 4) for x in (ancho // 4, ancho * 3 // 4)]
    rgb = imagen.convert("RGB")
    return "".join(
        "BRVAN"[
            [(255, 255, 255), (255, 0, 0), (0, 255, 0), (0, 0, 255), (0, 0, 0)].index(
                tuple(255 * (canal > 127) for canal in rgb.getpixel(punto))
            )
        ]
        for punto in puntos
    )


@pytest.mark.parametrize("formato", ["PNG", "JPEG", "WEBP"])
def test_se_reconoce_por_su_contenido_y_el_original_no_cambia(contexto, tmp_path, formato):
    # La extensión miente: da igual.
    ruta = _guardar(tmp_path / "Mi foto ñ.mp3", _cuadrantes(3840, 2160), format=formato)
    antes = ruta.read_bytes()
    preparada = _preparar(contexto, ruta)
    assert (preparada.format, preparada.size, preparada.mode) == ("PNG", (1920, 1080), "RGB")
    assert _colores(preparada) == "RVAB"
    assert ruta.read_bytes() == antes


@pytest.mark.parametrize(
    ("medidas", "salida"),
    [
        ((4000, 3000), (1920, 1080)),
        ((3000, 4000), (1920, 1080)),
        ((9000, 300), (533, 300)),
        ((300, 9000), (300, 169)),
        ((640, 480), (640, 360)),
        ((1, 1), (1, 1)),
        ((5000, 1), (2, 1)),
    ],
)
def test_se_recorta_por_el_centro_sin_deformarse(contexto, tmp_path, medidas, salida):
    ancho, alto = medidas
    x, y = np.meshgrid(np.arange(ancho), np.arange(alto))
    # Un círculo en el centro sigue siendo un círculo.
    radio = min(ancho, alto) / 5
    dentro = (x - ancho / 2 + 0.5) ** 2 + (y - alto / 2 + 0.5) ** 2 < radio**2
    preparada = _preparar(
        contexto, _guardar(tmp_path / "a.png", Image.fromarray((dentro * 255).astype(np.uint8)))
    )
    assert preparada.size == salida
    if min(medidas) >= 300:
        claros = np.asarray(preparada.convert("L")) > 127
        ancho_circulo, alto_circulo = claros.any(axis=0).sum(), claros.any(axis=1).sum()
        assert abs(int(ancho_circulo) - int(alto_circulo)) <= 2
        filas, columnas = np.nonzero(claros)
        assert abs(columnas.mean() - salida[0] / 2) < 1.5
        assert abs(filas.mean() - salida[1] / 2) < 1.5


@pytest.mark.parametrize("formato", ["PNG", "JPEG", "WEBP"])
@pytest.mark.parametrize(
    ("orientacion", "colores"),
    [
        (1, "RVAB"),
        (2, "VRBA"),
        (3, "BAVR"),
        (4, "ABRV"),
        (5, "RAVB"),
        (6, "ARBV"),
        (7, "BVAR"),
        (8, "VBRA"),
    ],
)
def test_se_respeta_la_orientacion_de_la_foto(contexto, tmp_path, formato, orientacion, colores):
    exif = Image.Exif()
    exif[0x0112] = orientacion
    # Vertical en el archivo: girada queda apaisada, y se recorta otro trozo.
    foto = _guardar(tmp_path / "foto", _cuadrantes(1500, 2000), format=formato, exif=exif)
    preparada = _preparar(contexto, foto)
    girada = orientacion >= 5
    assert preparada.size == ((1920, 1080) if girada else (1500, 844))
    assert _colores(preparada) == colores


def test_no_pasan_los_datos_de_la_foto(contexto, tmp_path):
    exif = Image.Exif()
    exif[0x010F] = "Mi teléfono"
    exif.get_ifd(0x8825)[1] = "N"
    foto = _guardar(tmp_path / "a.jpg", _cuadrantes(400, 300), exif=exif, comment=b"secreto")
    preparada = preparar_imagen(contexto, foto).ruta.read_bytes()
    trozos, i = [], 8
    while i < len(preparada):
        largo = int.from_bytes(preparada[i : i + 4])
        trozos.append(preparada[i + 4 : i + 8])
        i += largo + 12
    assert set(trozos) == {b"IHDR", b"IDAT", b"IEND"}


@pytest.mark.parametrize("modo", ["1", "L", "LA", "P", "RGB", "RGBA", "CMYK", "I;16"])
def test_se_admiten_todas_las_clases_de_color(contexto, tmp_path, modo):
    if modo == "I;16":
        rampa = np.linspace(0, 65535, 320).astype(np.uint16)
        original = Image.fromarray(np.tile(rampa, (180, 1)))
    else:
        rampa = np.tile(np.linspace(0, 255, 320).astype(np.uint8), (180, 1))
        original = Image.fromarray(rampa).convert("RGB").convert(modo)
    ruta = _guardar(tmp_path / "a", original, format="JPEG" if modo == "CMYK" else "PNG")
    preparada = _preparar(contexto, ruta)
    assert preparada.mode == "RGB"
    fila = np.asarray(preparada.convert("L"), int).mean(axis=0)
    assert fila[:20].mean() < 40
    assert fila[-20:].mean() > 215
    if modo != "1":
        assert abs(fila[160] - 128) < 6


@pytest.mark.parametrize("clase", ["RGBA", "LA", "P", "color"])
def test_se_conserva_la_transparencia(contexto, tmp_path, clase):
    datos = np.zeros((90, 160, 4), np.uint8)
    datos[:, :80] = (200, 200, 200, 255)
    imagen, opciones = Image.fromarray(datos), {}
    if clase == "LA":
        imagen = imagen.convert("LA")
    elif clase == "P":
        imagen = imagen.quantize(8)
    elif clase == "color":
        # Un PNG sin canal alfa puede decir qué color no se ve.
        imagen, opciones = imagen.convert("RGB"), {"transparency": (0, 0, 0)}
    preparada = _preparar(contexto, _guardar(tmp_path / "a.png", imagen, **opciones))
    assert preparada.mode == "RGBA"
    assert preparada.getpixel((40, 45))[3] == 255
    assert preparada.getpixel((40, 45))[0] == pytest.approx(200, abs=3)
    assert preparada.getpixel((120, 45))[3] == 0


@pytest.mark.parametrize("formato", ["PNG", "WEBP"])
def test_de_una_animada_se_usa_el_primer_fotograma(contexto, tmp_path, formato):
    primero, resto = Image.new("RGB", (64, 36), "red"), [Image.new("RGB", (64, 36), "blue")] * 3
    ruta = _guardar(
        tmp_path / "a", primero, format=formato, save_all=True, append_images=resto, duration=100
    )
    preparada = preparar_imagen(contexto, ruta)
    assert preparada.animada
    assert Image.open(preparada.ruta).getpixel((30, 18))[0] > 240


def test_un_jpg_con_varias_fotos_dentro_no_es_animado(contexto, tmp_path):
    """Muchos móviles guardan así una copia pequeña o un mapa de luz."""
    foto = _cuadrantes(640, 360)
    ruta = _guardar(tmp_path / "a.jpg", foto, format="MPO", save_all=True, append_images=[foto])
    preparada = preparar_imagen(contexto, ruta)
    assert not preparada.animada
    assert _colores(Image.open(preparada.ruta)) == "RVAB"


def test_se_tiene_en_cuenta_el_perfil_de_color(contexto, tmp_path):
    srgb = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
    # Con los nombres cambiados, dice que su rojo es el verde de las pantallas, y al revés.
    cambiado = srgb.replace(b"rXYZ", b"????").replace(b"gXYZ", b"rXYZ").replace(b"????", b"gXYZ")
    for perfil, esperado in ((srgb, "R"), (cambiado, "V"), (b"no es un perfil", "R")):
        for formato in ("PNG", "JPEG", "WEBP"):
            ruta = tmp_path / "a"
            Image.new("RGB", (64, 36), "red").save(ruta, formato, icc_profile=perfil)
            assert _colores(_preparar(contexto, ruta)) == esperado * 4


def _png_que_miente(ancho, alto):
    def trozo(tipo, datos):
        return (
            struct.pack(">I", len(datos))
            + tipo
            + datos
            + struct.pack(">I", zlib.crc32(tipo + datos))
        )

    cabecera = struct.pack(">IIBBBBB", ancho, alto, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + trozo(b"IHDR", cabecera)
        + trozo(b"IDAT", zlib.compress(bytes(1000)))
        + trozo(b"IEND", b"")
    )


def _webp_que_miente(ancho, alto):
    vp8x = b"VP8X" + struct.pack("<I", 10) + bytes(4)
    vp8x += (ancho - 1).to_bytes(3, "little") + (alto - 1).to_bytes(3, "little")
    return b"RIFF" + struct.pack("<I", len(vp8x) + 4) + b"WEBP" + vp8x


def _jpg_que_miente(ancho, alto):
    salida = io.BytesIO()
    Image.new("RGB", (16, 16)).save(salida, "JPEG")
    datos = bytearray(salida.getvalue())
    i = datos.index(b"\xff\xc0") + 5
    datos[i : i + 4] = struct.pack(">HH", alto, ancho)
    return bytes(datos)


@pytest.mark.parametrize(
    "contenido",
    [
        _png_que_miente(100_000, 100_000),
        _webp_que_miente(16_000, 16_000),
        _jpg_que_miente(65_000, 65_000),
    ],
)
def test_una_imagen_enorme_se_rechaza_sin_decodificarla(contexto, tmp_path, monkeypatch, contenido):
    ruta = tmp_path / "Enorme.png"
    ruta.write_bytes(contenido)

    def no(*_):
        raise AssertionError("Se ha decodificado")

    monkeypatch.setattr(preparacion, "_reducir", no)
    with pytest.raises(ErrorTubos) as fallo:
        preparar_imagen(contexto, ruta)
    assert fallo.value.codigo == "imagen_demasiado_grande"
    assert "«Enorme.png»" in fallo.value.mensaje
    assert "60 millones" in fallo.value.mensaje


def test_un_archivo_que_ocupa_demasiado_no_se_lee_entero(contexto, tmp_path, monkeypatch):
    monkeypatch.setattr(preparacion, "BYTES_MAXIMOS", 1_000_000)
    ruta = tmp_path / "a.png"
    ruta.write_bytes(b"\x89PNG\r\n\x1a\n" + bytes(2_000_000))
    with pytest.raises(ErrorTubos, match="ocupa más de 1 MB"):
        preparar_imagen(contexto, ruta)


def _imagen(formato, medidas=(640, 480)):
    salida = io.BytesIO()
    crear_imagen("detalle", *medidas).save(salida, formato)
    return salida.getvalue()


@pytest.mark.parametrize("formato", ["PNG", "JPEG", "WEBP"])
def test_una_imagen_danada_se_explica(contexto, tmp_path, formato):
    bueno = _imagen(formato)
    ruta = tmp_path / "Rota.jpg"
    for parte in (0.01, 0.3, 0.9):
        ruta.write_bytes(bueno[: max(20, int(len(bueno) * parte))])
        with pytest.raises(ErrorTubos) as fallo:
            preparar_imagen(contexto, ruta)
        assert fallo.value.codigo == "imagen_danada"
        assert "«Rota.jpg»" in fallo.value.mensaje
    assert list(contexto.carpeta.iterdir()) == []


@pytest.mark.parametrize("contenido", [b"", b"hola", b"GIF89a" + bytes(50), b"RIFF1234WAVEfmt "])
def test_lo_que_no_es_una_imagen_se_explica(contexto, tmp_path, contenido):
    ruta = tmp_path / "Foto.png"
    ruta.write_bytes(contenido)
    with pytest.raises(ErrorTubos) as fallo:
        preparar_imagen(contexto, ruta)
    assert fallo.value.codigo == "imagen_no_reconocida"
    ruta.unlink()
    with pytest.raises(ErrorTubos) as fallo:
        preparar_imagen(contexto, ruta)
    assert fallo.value.codigo == "imagen_sin_acceso"


@pytest.mark.parametrize("formato", ["PNG", "JPEG", "WEBP"])
def test_mil_archivos_estropeados_al_azar_dan_una_imagen_o_un_mensaje(contexto, tmp_path, formato):
    azar = np.random.default_rng(3)
    bueno = np.frombuffer(_imagen(formato, (96, 64)), np.uint8)
    ruta = tmp_path / "a"
    codigos = set()
    for i in range(1000):
        roto = bueno.copy()
        # La mitad, solo en la cabecera, que es donde están las medidas.
        hasta = len(roto) if i % 2 else min(200, len(roto))
        donde = azar.integers(0, hasta, azar.integers(1, 6))
        roto[donde] = azar.integers(0, 256, len(donde))
        ruta.write_bytes(roto[: azar.integers(20, len(roto) + 1) if i % 5 == 0 else None].tobytes())
        try:
            assert _preparar(contexto, ruta).size <= (1920, 1080)
        except ErrorTubos as fallo:
            codigos.add(fallo.codigo)
    assert codigos <= {"imagen_danada", "imagen_no_reconocida", "imagen_demasiado_grande"}
    assert "imagen_danada" in codigos


def test_se_puede_cancelar(contexto, tmp_path):
    ruta = _guardar(tmp_path / "a.png", _cuadrantes(64, 36))
    contexto._cancelado.set()
    with pytest.raises(TrabajoCancelado):
        preparar_imagen(contexto, ruta)
    assert list(contexto.carpeta.iterdir()) == []


def _terminar(puente, respuesta):
    job_id = respuesta["datos"]["job_id"]
    fin = time.monotonic() + 30
    while (trabajo := puente.consultar_trabajo(job_id)["datos"])["estado"] in (
        "pendiente",
        "en_curso",
    ):
        assert time.monotonic() < fin
        time.sleep(0.01)
    return trabajo


def test_llega_por_el_servidor_y_sin_decir_donde_esta(puente, elegidas, tmp_path):
    ruta = _guardar(tmp_path / "Playa.jpg", _cuadrantes(2000, 1500))
    elegidas += [ruta, ruta, None]
    trabajo = _terminar(puente, puente.elegir_imagen())
    assert trabajo["error"] is None
    imagen = trabajo["resultado"]
    assert imagen["nombre"] == "Playa.jpg"
    assert not imagen["animada"]
    assert str(tmp_path) not in str(trabajo)
    assert len(str(trabajo)) < 1000
    with urllib.request.urlopen(imagen["direccion"], timeout=5) as respuesta:
        assert respuesta.headers["Content-Type"] == "image/png"
        assert _colores(Image.open(io.BytesIO(respuesta.read()))) == "RVAB"
    # La misma imagen otra vez no ocupa más.
    assert _terminar(puente, puente.elegir_imagen())["resultado"] == imagen
    assert len(list((tmp_path / "temporales" / "medios").iterdir())) == 1
    assert puente.elegir_imagen()["datos"] == {"job_id": None}


def test_un_fallo_no_deja_nada(puente, elegidas, tmp_path):
    ruta = tmp_path / "x.png"
    ruta.write_bytes(_imagen("PNG")[:-100])
    elegidas.append(ruta)
    trabajo = _terminar(puente, puente.elegir_imagen())
    assert trabajo["error"]["codigo"] == "imagen_danada"
    assert [r for r in (tmp_path / "temporales").rglob("*") if r.is_file()] == []
