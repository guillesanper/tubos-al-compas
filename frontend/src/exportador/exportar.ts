import type { AjustesVista } from "../motor-animacion/dibujar";
import type { ErrorApi, Escena, RecepcionVideo, VideoRecibido } from "../puente/contratos";
import { ErrorPuente, llamar, seguirTrabajo } from "../puente/puente";
import { admiteH264 } from "./compatibilidad";
import { descartar } from "./envio";
import { contarFotogramas, type Formato } from "./formato";
import type { Encargo, Mensaje, Via, VideoCreado } from "./mensajes";

export interface Exportacion {
  escena: Escena;
  /** La imagen de fondo se copia al empezar: después se puede cambiar o quitar. */
  ajustes: AjustesVista;
  formato: Formato;
  /** Al activarse, la exportación se detiene y se borra lo hecho. */
  senal?: AbortSignal;
  alAvanzar?: (hechos: number, total: number) => void;
  /** Avisa de la vía al empezar. Si se llama otra vez, el vídeo ha vuelto a empezar. */
  alElegirVia?: (via: Via) => void;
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
 * Fallos del codificador del navegador, en los que FFmpeg puede hacerlo bien. No están los
 * del envío, como un disco lleno, porque se repetirían.
 */
const PASAN_A_FFMPEG = ["h264_no_disponible", "exportacion_fallida"];

/**
 * Crea el vídeo sin audio y lo deja en el backend. Usa WebCodecs y, si este equipo no
 * tiene H.264 o falla a medias, empieza de nuevo con FFmpeg.
 *
 * Si falla lanza `ErrorPuente`, y si se cancela, el motivo de la señal. En los
 * dos casos ha terminado todos los programas y ha borrado lo que hubiera en el servidor.
 */
export async function exportarVideo(exportacion: Exportacion): Promise<VideoExportado> {
  const { formato, senal, alElegirVia } = exportacion;
  senal?.throwIfAborted();
  if (await admiteH264(formato)) {
    alElegirVia?.("webcodecs");
    try {
      return await conWebCodecs(exportacion);
    } catch (fallo) {
      if (!(fallo instanceof ErrorPuente && PASAN_A_FFMPEG.includes(fallo.detalle.codigo))) {
        throw fallo;
      }
      console.warn("Se vuelve a empezar con FFmpeg.", fallo);
    }
  }
  senal?.throwIfAborted();
  alElegirVia?.("ffmpeg");
  return conFfmpeg(exportacion);
}

async function conWebCodecs(exportacion: Exportacion): Promise<VideoExportado> {
  const { escena, ajustes, formato, senal, alAvanzar } = exportacion;
  const recepcion: RecepcionVideo = await llamar((api) => api.abrir_recepcion_video());
  try {
    const { direccion } = recepcion;
    const encargo: Encargo = { via: "webcodecs", escena, ajustes, formato, direccion };
    return { id: recepcion.id, ...(await encargar(encargo, senal, alAvanzar)) };
  } catch (fallo) {
    await descartar(recepcion.direccion);
    throw fallo;
  }
}

async function conFfmpeg(exportacion: Exportacion): Promise<VideoExportado> {
  const { escena, ajustes, formato, senal, alAvanzar } = exportacion;
  const { ancho, alto, fps } = formato;
  const fotogramas = contarFotogramas(escena.duracion, fps, ajustes.anticipacion);
  const { job_id, direccion } = await llamar((api) =>
    api.codificar_video(ancho, alto, fps, fotogramas),
  );
  const cancelar = () => llamar((api) => api.cancelar_trabajo(job_id));

  let fallo: unknown = null;
  try {
    const encargo: Encargo = { via: "ffmpeg", escena, ajustes, formato, direccion };
    await encargar(encargo, senal, alAvanzar);
  } catch (motivo) {
    fallo = motivo;
    await cancelar();
  }
  // Se espera siempre al final: entonces FFmpeg ya no está y su carpeta se ha borrado.
  const final = await seguirTrabajo(job_id, () => {
    if (senal?.aborted) cancelar().catch(console.error);
  });
  if (final.estado === "completado") {
    const video = final.resultado as VideoRecibido;
    if (!fallo && !senal?.aborted) return { id: video.id, fotogramas, tamano: video.tamano };
    await descartar(video.direccion);
  }
  senal?.throwIfAborted();
  // Si FFmpeg ha fallado, su motivo explica también el del envío.
  if (final.error) throw new ErrorPuente(final.error);
  throw fallo ?? new ErrorPuente(NO_ARRANCA);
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
