import type { ErrorApi, Escena, RecepcionVideo } from "../puente/contratos";
import { ErrorPuente, llamar } from "../puente/puente";
import { descartar } from "./envio";
import type { Formato } from "./formato";
import type { Encargo, Mensaje, VideoCreado } from "./mensajes";

export interface Exportacion {
  escena: Escena;
  anticipacion: number;
  formato: Formato;
  /** Al activarse, la exportación se detiene y se borra lo hecho. */
  senal?: AbortSignal;
  alAvanzar?: (hechos: number, total: number) => void;
}

export interface VideoExportado extends VideoCreado {
  /** Identifica el vídeo en el backend. */
  id: string;
}

const NO_ARRANCA: ErrorApi = {
  codigo: "exportacion_no_arranca",
  mensaje: "No se ha podido iniciar la exportación.",
  solucion: "Reinicia la aplicación y vuelve a intentarlo.",
};

/**
 * Crea el vídeo sin audio en un worker y lo deja en el backend.
 *
 * Si falla lanza `ErrorPuente`, y si se cancela, el motivo de la señal. En los
 * dos casos termina el worker y borra lo que haya llegado al servidor.
 */
export async function exportarVideo(exportacion: Exportacion): Promise<VideoExportado> {
  const { escena, anticipacion, formato, senal, alAvanzar } = exportacion;
  senal?.throwIfAborted();
  const recepcion: RecepcionVideo = await llamar((api) => api.abrir_recepcion_video());
  try {
    const encargo = { escena, anticipacion, formato, direccion: recepcion.direccion };
    return { id: recepcion.id, ...(await encargar(encargo, senal, alAvanzar)) };
  } catch (fallo) {
    await descartar(recepcion.direccion);
    throw fallo;
  }
}

function encargar(
  encargo: Encargo,
  senal: AbortSignal | undefined,
  alAvanzar: Exportacion["alAvanzar"],
): Promise<VideoCreado> {
  const trabajador = new Worker(new URL("./trabajador.ts", import.meta.url), { type: "module" });
  const fin = new AbortController();
  return new Promise<VideoCreado>((resolver, rechazar) => {
    // Puede haberse cancelado mientras respondía el backend.
    if (senal?.aborted) rechazar(senal.reason);
    senal?.addEventListener("abort", () => rechazar(senal.reason), { signal: fin.signal });
    trabajador.onmessage = ({ data }: MessageEvent<Mensaje>) => {
      if (data.tipo === "avance") alAvanzar?.(data.hechos, data.total);
      else if (data.tipo === "terminado") resolver(data.video);
      else rechazar(new ErrorPuente(data.error));
    };
    trabajador.onerror = (evento) => {
      console.error(evento);
      rechazar(new ErrorPuente(NO_ARRANCA));
    };
    trabajador.postMessage(encargo);
  }).finally(() => {
    // Terminarlo corta de golpe el dibujo, el codificador y los envíos.
    trabajador.terminate();
    fin.abort();
  });
}
