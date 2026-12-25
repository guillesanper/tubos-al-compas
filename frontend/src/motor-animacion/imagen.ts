/** La foto que se puede poner detrás de todo. */

import type { Contexto2D } from "./lienzo";
import { mezclar } from "./color";
import type { Tema } from "./temas";

export interface ImagenDeFondo {
  /** Dos imágenes distintas no pueden tener el mismo: con él se sabe si hay que redibujar. */
  id: string;
  mapa: ImageBitmap;
  /** Cuánto la tapa el color del fondo, de 0 a 1. La oscurece o, con el blanco, la aclara. */
  velo: number;
}

/** Con este se lee todo aunque la foto sea blanca o, con el fondo blanco, negra. */
export const VELO_INICIAL = 0.65;

/** Rellena el lienzo sin deformarla. Lo que sobra se recorta por igual a los dos lados. */
export function pintarImagen(
  contexto: Contexto2D,
  { mapa, velo }: ImagenDeFondo,
  ancho: number,
  alto: number,
  tema: Tema,
): void {
  const escala = Math.max(ancho / mapa.width, alto / mapa.height);
  const [w, h] = [mapa.width * escala, mapa.height * escala];
  contexto.imageSmoothingQuality = "high";
  contexto.drawImage(mapa, (ancho - w) / 2, (alto - h) / 2, w, h);
  contexto.globalAlpha = velo;
  contexto.fillStyle = mezclar(tema.fondo[0], tema.fondo[1], 0.5);
  contexto.fillRect(0, 0, ancho, alto);
  contexto.globalAlpha = 1;
}
