/**
 * Exporta un vídeo como lo hace la aplicación y envía el resultado al servidor.
 *
 * La abre herramientas/exportacion.py en un navegador o en la ventana de
 * escritorio. No forma parte de la aplicación.
 */

import { exportarVideo } from "../src/exportador/exportar";
import type { Formato } from "../src/exportador/formato";
import type { Via } from "../src/exportador/mensajes";
import type { Fondo } from "../src/motor-animacion/temas";
import { leerImagen } from "../src/puente/imagen";
import type { ApiPuente, Escena } from "../src/puente/contratos";
import { ErrorPuente } from "../src/puente/puente";

interface Prueba {
  escena: Escena;
  anticipacion: number;
  fondo: Fondo;
  /** Con `velo`, la página usa la imagen que hay en `../imagen.png`. */
  velo: number | null;
  formato: Formato;
  /** Donde se envía el informe. */
  informe: string;
  /** En la ventana de escritorio es falso: allí pywebview publica el puente. */
  puente_por_http: boolean;
  /** Quita WebCodecs de la página, como en un navegador que no lo tiene. */
  sin_webcodecs: boolean;
  /** Fotograma en el que se cancela, o `null` para llegar al final. */
  cancelar_en: number | null;
}

const METODOS = [
  "estado_aplicacion",
  "abrir_recepcion_video",
  "codificar_video",
  "consultar_trabajo",
  "cancelar_trabajo",
] as const satisfies ReadonlyArray<keyof ApiPuente>;

/** En un navegador no hay puente: la herramienta atiende las llamadas por HTTP. */
const llamarPorHttp =
  (metodo: string) =>
  async (...argumentos: unknown[]) =>
    (
      await fetch(`../../puente/${metodo}`, { method: "POST", body: JSON.stringify(argumentos) })
    ).json();

const estado = document.querySelector("#estado")!;

async function ejecutar(prueba: Prueba): Promise<object> {
  const { escena, anticipacion, fondo, velo, formato } = prueba;
  const { puente_por_http, sin_webcodecs, cancelar_en } = prueba;
  if (puente_por_http)
    window.pywebview = { api: Object.fromEntries(METODOS.map((m) => [m, llamarPorHttp(m)])) };
  if (sin_webcodecs) Object.assign(window, { VideoEncoder: undefined });

  const vias: Via[] = [];
  const control = new AbortController();
  const mapa = velo === null ? null : await leerImagen("../imagen.png");
  const imagen = mapa && { id: "imagen", mapa, velo: velo! };
  const inicio = performance.now();
  try {
    const video = await exportarVideo({
      escena,
      ajustes: { anticipacion, fondo, imagen },
      formato,
      senal: control.signal,
      alElegirVia: (via) => vias.push(via),
      alAvanzar: (hechos, total) => {
        estado.textContent = `Exportando: ${hechos} de ${total} fotogramas`;
        if (cancelar_en !== null && hechos >= cancelar_en) control.abort();
      },
    });
    return { fin: "terminado", vias, video, segundos: (performance.now() - inicio) / 1000 };
  } catch (fallo) {
    if (control.signal.aborted) return { fin: "cancelado", vias };
    const error = fallo instanceof ErrorPuente ? fallo.detalle : String(fallo);
    return { fin: "error", vias, error };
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
