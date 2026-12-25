"""Arranque de la versión instalada, que no tiene consola."""

import logging
import sys

import pytest
from tubos import __main__ as arranque
from tubos import aplicacion, rutas, webview2
from tubos.errores import ErrorTubos


@pytest.fixture
def arrancar(tmp_path, monkeypatch):
    """Arranca sin consola. Devuelve el código de salida y los avisos mostrados en una ventana."""
    avisos = []
    monkeypatch.setattr(arranque, "carpeta_datos", lambda: tmp_path)
    monkeypatch.setattr(arranque, "mostrar_error", lambda *partes: avisos.append(partes) or True)
    general = logging.getLogger()

    def hacerlo(*argumentos):
        # Aquí y no antes: pytest cambia la salida y el registro al empezar cada prueba.
        with monkeypatch.context() as cambios:
            cambios.setattr(sys, "argv", ["tubos", *argumentos])
            cambios.setattr(sys, "stdout", None)
            cambios.setattr(sys, "stderr", None)
            cambios.setattr(general, "handlers", [])
            codigo = arranque.principal()
            for salida in general.handlers:
                salida.close()
        return codigo, avisos

    return hacerlo


def test_sin_consola_se_puede_escribir(arrancar, monkeypatch):
    monkeypatch.setattr(aplicacion, "abrir", lambda solo_comprobar: print("hola") or True)
    assert arrancar() == (0, [])


def test_un_fallo_inesperado_se_ve_en_una_ventana(arrancar, monkeypatch, tmp_path):
    def fallar(solo_comprobar):
        raise RuntimeError("motivo")

    monkeypatch.setattr(aplicacion, "abrir", fallar)
    codigo, avisos = arrancar()
    assert codigo == 1
    assert "tubos.log" in avisos[0][0]
    assert "motivo" in (tmp_path / "tubos.log").read_text(encoding="utf-8")


def test_si_falta_webview2_ofrece_descargarlo(arrancar, monkeypatch):
    abiertas = []
    monkeypatch.setattr(webview2, "hay_webview2", lambda: False)
    monkeypatch.setattr(arranque.webbrowser, "open", abiertas.append)
    codigo, avisos = arrancar()
    assert codigo == 1
    assert "Falta WebView2" in avisos[0][0]
    assert abiertas == [webview2.DESCARGA]


def test_al_comprobar_no_se_queda_esperando(arrancar, monkeypatch):
    monkeypatch.setattr(webview2, "hay_webview2", lambda: False)
    assert arrancar("--comprobar-arranque") == (1, [])


@pytest.mark.skipif(sys.platform != "win32", reason="WebView2 solo existe en Windows")
def test_encuentra_webview2():
    assert webview2.hay_webview2()


def test_la_version_instalada_solo_usa_sus_programas(monkeypatch, tmp_path):
    monkeypatch.setattr(sys, "_MEIPASS", str(tmp_path), raising=False)
    with pytest.raises(ErrorTubos, match="Vuelve a instalar"):
        rutas.buscar_programa("ffmpeg")
