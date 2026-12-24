/**
 * Exporta un vídeo como lo hará la aplicación y envía el resultado al servidor.
 *
 * La abre herramientas/exportacion.py en un navegador o en la ventana de
 * escritorio. No forma parte de la aplicación.
 */

import { exportarVideo } from "../src/exportador/exportar";
import type { Formato } from "../src/exportador/formato";
import type { Escena, RecepcionVideo } from "../src/puente/contratos";
import { ErrorPuente } from "../src/puente/puente";

interface Prueba {
  escena: Escena;
  anticipacion: number;
  formato: Formato;
  recepcion: RecepcionVideo;
  /** Donde se envía el informe. */
  informe: string;
  /** Fotograma en el que se cancela, o `null` para llegar al final. */
  cancelar_en: number | null;
}

const estado = document.querySelector("#estado")!;

async function ejecutar(prueba: Prueba): Promise<object> {
  const { escena, anticipacion, formato, recepcion, cancelar_en } = prueba;
  // Fuera de la aplicación no hay puente: solo hace falta esta llamada.
  const abrir_recepcion_video = async () => ({ ok: true, datos: recepcion, error: null }) as const;
  window.pywebview = { api: { estado_aplicacion: async () => null!, abrir_recepcion_video } };

  const control = new AbortController();
  const inicio = performance.now();
  try {
    const video = await exportarVideo({
      escena,
      anticipacion,
      formato,
      senal: control.signal,
      alAvanzar: (hechos, total) => {
        estado.textContent = `Exportando: ${hechos} de ${total} fotogramas`;
        if (cancelar_en !== null && hechos >= cancelar_en) control.abort();
      },
    });
    return { fin: "terminado", video, segundos: (performance.now() - inicio) / 1000 };
  } catch (fallo) {
    if (control.signal.aborted) return { fin: "cancelado" };
    return { fin: "error", error: fallo instanceof ErrorPuente ? fallo.detalle : String(fallo) };
  }
}

const prueba: Prueba = await (await fetch("../prueba.json")).json();
const informe = { ...(await ejecutar(prueba)), navegador: navigator.userAgent };
const cuerpo = new TextEncoder().encode(JSON.stringify(informe));
await fetch(prueba.informe, {
  method: "PUT",
  headers: { "Content-Range": `bytes 0-${cuerpo.length - 1}/*` },
  body: cuerpo,
});
estado.textContent = "Terminado. Ya se puede cerrar.";
