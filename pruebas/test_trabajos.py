import sys
import threading
import time

import pytest
from tubos.contratos import EstadoTrabajo, ProgramaExterno, Trabajo
from tubos.errores import ErrorTubos
from tubos.trabajos import GestorTrabajos
from tubos.trabajos.gestor import _Entrada

FINALES = {EstadoTrabajo.COMPLETADO, EstadoTrabajo.CANCELADO, EstadoTrabajo.ERROR}


@pytest.fixture
def gestor(tmp_path):
    gestor = GestorTrabajos(tmp_path / "temporales")
    yield gestor
    gestor.cerrar()


def esperar_a(condicion, limite=15):
    fin = time.monotonic() + limite
    while not condicion():
        assert time.monotonic() < fin, "Se ha agotado la espera"
        time.sleep(0.01)


def esperar_final(gestor, job_id):
    esperar_a(lambda: gestor.consultar(job_id).estado in FINALES)
    return gestor.consultar(job_id)


def test_completa_con_progreso_y_resultado(gestor):
    seguir = threading.Event()

    def funcion(contexto):
        contexto.avanzar(0.5, "A medias")
        seguir.wait(10)
        return ProgramaExterno(nombre="prueba", version="1")

    job_id = gestor.iniciar("prueba", funcion)
    esperar_a(lambda: gestor.consultar(job_id).progreso == 0.5)
    assert gestor.consultar(job_id).estado == EstadoTrabajo.EN_CURSO
    assert gestor.consultar(job_id).mensaje == "A medias"
    seguir.set()
    trabajo = esperar_final(gestor, job_id)
    assert trabajo.estado == EstadoTrabajo.COMPLETADO
    assert trabajo.progreso == 1
    assert trabajo.resultado == {"nombre": "prueba", "version": "1"}


@pytest.mark.parametrize(
    ("fallo", "codigo"),
    [(ErrorTubos("previsto", "Qué.", "Cómo."), "previsto"), (ValueError("x"), "error_inesperado")],
)
def test_informa_de_los_errores_y_limpia(gestor, tmp_path, fallo, codigo):
    def funcion(contexto):
        (contexto.carpeta / "a.tmp").write_text("x")
        raise fallo

    trabajo = esperar_final(gestor, gestor.iniciar("prueba", funcion))
    assert trabajo.estado == EstadoTrabajo.ERROR
    assert trabajo.error.codigo == codigo
    assert trabajo.error.solucion
    assert list((tmp_path / "temporales").iterdir()) == []


def test_cancelado_antes_de_empezar_aun_recoge_sus_archivos(tmp_path):
    recogido = threading.Event()

    def funcion(contexto):
        recogido.set()
        contexto.avanzar(0, "")

    cancelado = threading.Event()
    cancelado.set()
    gestor = GestorTrabajos(tmp_path / "temporales")
    entrada = _Entrada(
        Trabajo(
            job_id="1",
            tipo="prueba",
            estado=EstadoTrabajo.PENDIENTE,
            progreso=0,
            mensaje="",
            resultado=None,
            error=None,
        ),
        cancelado=cancelado,
    )
    gestor._trabajar("1", entrada, funcion)
    assert recogido.is_set()
    assert entrada.datos.estado == EstadoTrabajo.CANCELADO


def test_cancelar_termina_tambien_los_procesos_nietos(gestor, tmp_path):
    latido = tmp_path / "latido"
    nieto = (
        "import sys, time\nwhile True:\n    open(sys.argv[1], 'a').write('x'); time.sleep(0.02)\n"
    )
    hijo = (
        "import subprocess, sys\nsubprocess.run([sys.executable, '-c', sys.argv[1], sys.argv[2]])\n"
    )

    def funcion(contexto):
        (contexto.carpeta / "a.tmp").write_text("x")
        contexto.ejecutar([sys.executable, "-c", hijo, nieto, latido])

    job_id = gestor.iniciar("prueba", funcion)
    esperar_a(lambda: latido.exists() and latido.stat().st_size > 2)
    gestor.cancelar(job_id)
    assert esperar_final(gestor, job_id).estado == EstadoTrabajo.CANCELADO
    tamano = latido.stat().st_size
    time.sleep(0.5)
    assert latido.stat().st_size == tamano
    assert list((tmp_path / "temporales").iterdir()) == []


def test_un_programa_que_falla_da_un_error_claro(gestor):
    orden = [sys.executable, "-c", "import sys; print('motivo'); sys.exit(3)"]
    trabajo = esperar_final(gestor, gestor.iniciar("prueba", lambda c: c.ejecutar(orden) and None))
    assert trabajo.error.codigo == "programa_con_error"
    assert "3: motivo" in trabajo.error.mensaje


def test_una_salida_enorme_no_bloquea(gestor):
    lineas = []
    orden = [sys.executable, "-c", "for i in range(50000): print('línea', i)"]

    def funcion(contexto):
        contexto.ejecutar(orden, lineas.append)

    trabajo = esperar_final(gestor, gestor.iniciar("prueba", funcion))
    assert trabajo.estado == EstadoTrabajo.COMPLETADO
    assert len(lineas) == 50000


def test_cerrar_cancela_borra_y_no_admite_mas(tmp_path):
    gestor = GestorTrabajos(tmp_path / "temporales")
    orden = [sys.executable, "-c", "import time; time.sleep(60)"]
    job_id = gestor.iniciar("prueba", lambda c: c.ejecutar(orden) and None)
    inicio = time.monotonic()
    gestor.cerrar()
    assert time.monotonic() - inicio < 10
    assert gestor.consultar(job_id).estado == EstadoTrabajo.CANCELADO
    assert not (tmp_path / "temporales").exists()
    with pytest.raises(ErrorTubos, match="cerrando"):
        gestor.iniciar("prueba", lambda c: None)


def test_escribir_mucho_no_bloquea_aunque_el_programa_responda_mucho(gestor):
    lineas = []
    orden = [sys.executable, "-c", "import sys\nfor linea in sys.stdin: print(linea, end='')"]

    def funcion(contexto):
        def escribir(entrada):
            with entrada:
                entrada.write(b"0123456789\n" * 100_000)

        contexto.ejecutar(
            orden,
            lineas.append,
            lambda entrada: threading.Thread(target=escribir, args=(entrada,)).start(),
        )

    trabajo = esperar_final(gestor, gestor.iniciar("prueba", funcion))
    assert trabajo.estado == EstadoTrabajo.COMPLETADO, trabajo.error
    assert len(lineas) == 100_000
