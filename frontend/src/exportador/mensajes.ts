/** Lo que se dicen la página y el worker. */

import type { ErrorApi, Escena } from "../puente/contratos";
import type { Formato } from "./formato";

export interface Encargo {
  escena: Escena;
  anticipacion: number;
  formato: Formato;
  /** Donde el servidor local recibe el vídeo. */
  direccion: string;
}

export interface VideoCreado {
  fotogramas: number;
  /** En bytes. El backend lo usa para saber que ha llegado entero. */
  tamano: number;
}

export type Mensaje =
  | { tipo: "avance"; hechos: number; total: number }
  | { tipo: "terminado"; video: VideoCreado }
  | { tipo: "error"; error: ErrorApi };
