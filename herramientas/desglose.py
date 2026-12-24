"""En qué se va el tiempo de cada fotograma del plan B, sin tocar la aplicación.

Añade cronómetros a una copia de la página y a las funciones del servidor.
"""

import contextlib
import shutil
import time
from collections.abc import Iterator
from pathlib import Path

from tubos.api.puente import Puente
from tubos.servidor.entradas import EntradaFotogramas
from tubos.servidor.servidor import _Peticion

# Se antepone al código del worker. Antes de decir que ha terminado, envía sus tiempos.
_CRONOMETROS = """\
{
  const tiempos = { fotogramas: 0, total: 0, dibujar: 0, leer: 0, convertir: 0 };
  const lienzo = OffscreenCanvasRenderingContext2D.prototype;
  const { reset, getImageData } = lienzo;
  let primero = 0;
  let inicio = 0;
  // Con `reset` empieza cada fotograma.
  lienzo.reset = function () {
    inicio = performance.now();
    primero ||= inicio;
    reset.call(this);
  };
  lienzo.getImageData = function (...datos) {
    const antes = performance.now();
    const imagen = getImageData.apply(this, datos);
    const despues = performance.now();
    tiempos.fotogramas++;
    tiempos.dibujar += antes - inicio;
    tiempos.leer += despues - antes;
    // Se ejecuta en cuanto el worker se para a esperar, ya con el fotograma convertido.
    queueMicrotask(() => {
      tiempos.convertir += performance.now() - despues;
    });
    return imagen;
  };
  const avisar = self.postMessage.bind(self);
  self.postMessage = async (mensaje) => {
    if (mensaje.tipo === "terminado") {
      tiempos.total = performance.now() - primero;
      const direccion = new URL("../../puente/anotar_tiempos", self.location.href);
      await fetch(direccion, { method: "POST", body: JSON.stringify([tiempos]) });
    }
    avisar(mensaje);
  };
}
"""


@contextlib.contextmanager
def desglosar(pagina: Path, copia: Path) -> Iterator[dict[str, float]]:
    """Deja en `copia` la página con cronómetros y, al salir, rellena lo que devuelve.

    Son milisegundos por fotograma. `dibujar`, `leer` y `convertir` ocupan al worker, y
    `esperar` es lo que está parado hasta que puede dar el siguiente. A la vez, en el
    servidor, `recibir` es leer el fotograma de la red y `ffmpeg`, esperar a que lo lea.
    """
    shutil.copytree(pagina, copia)
    [trabajador] = copia.glob("assets/trabajador-*.js")
    trabajador.write_text(
        _CRONOMETROS + trabajador.read_text(encoding="utf-8"), encoding="utf-8", newline="\n"
    )
    sumas = {"servidor": 0.0, "ffmpeg": 0.0}
    tiempos: dict[str, float] = {}
    resultado: dict[str, float] = {}

    def cronometrar(clase: type, metodo: str, nombre: str):
        original = getattr(clase, metodo)

        def medido(*datos):
            antes = time.perf_counter()
            try:
                return original(*datos)
            finally:
                sumas[nombre] += (time.perf_counter() - antes) * 1000

        setattr(clase, metodo, medido)
        return lambda: setattr(clase, metodo, original)

    deshacer = [
        cronometrar(_Peticion, "do_PUT", "servidor"),
        cronometrar(EntradaFotogramas, "escribir", "ffmpeg"),
    ]
    Puente.anotar_tiempos = lambda _, datos: tiempos.update(datos)
    try:
        yield resultado
    finally:
        del Puente.anotar_tiempos
        for volver in deshacer:
            volver()
    if fotogramas := tiempos.pop("fotogramas", 0):
        ocupado = tiempos["dibujar"] + tiempos["leer"] + tiempos["convertir"]
        tiempos["esperar"] = tiempos["total"] - ocupado
        tiempos["recibir"] = sumas["servidor"] - sumas["ffmpeg"]
        tiempos["ffmpeg"] = sumas["ffmpeg"]
        for nombre, valor in tiempos.items():
            resultado[nombre] = round(valor / fotogramas, 2)
