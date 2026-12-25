/** Lo que se dicen la página y el worker. */

import type { AjustesVista } from "../motor-animacion/dibujar";
import type { ErrorApi, Escena } from "../puente/contratos";
import type { Formato } from "./formato";

/** Quién comprime el vídeo: el navegador con WebCodecs o, como plan B, FFmpeg. */
export type Via = "webcodecs" | "ffmpeg";

export interface Encargo {
  via: Via;
  escena: Escena;
  ajustes: AjustesVista;
  formato: Formato;
  /** Donde el servidor local recibe el vídeo o, con FFmpeg, los fotogramas. */
  direccion: string;
}

export interface VideoCreado {
  fotogramas: number;
  /** Bytes enviados. El backend los usa para saber que el vídeo ha llegado entero. */
  tamano: number;
}

export type Mensaje =
  | { tipo: "avance"; hechos: number; total: number }
  | { tipo: "terminado"; video: VideoCreado }
  | { tipo: "error"; error: ErrorApi };
