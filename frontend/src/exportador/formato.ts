/** Tamaños, fotogramas por segundo y tiempos del vídeo. */

export const RESOLUCIONES = [
  { ancho: 1280, alto: 720 },
  { ancho: 1920, alto: 1080 },
] as const;
export const FOTOGRAMAS_POR_SEGUNDO = [30, 60] as const;

export type Formato = (typeof RESOLUCIONES)[number] & {
  fps: (typeof FOTOGRAMAS_POR_SEGUNDO)[number];
};

/** Margen para el redondeo de los decimales, en fotogramas. */
const TOLERANCIA = 1e-6;

/**
 * Instante de la escena que muestra el fotograma `n`. Sale siempre de su número:
 * sumar duraciones acumularía error. Es negativo mientras cae el primer golpe.
 *
 * Lleva sumada la tolerancia, menos de 0,1 µs. Sin ella, un golpe que cae justo en un
 * fotograma podría verse en el siguiente: la resta da a veces una pizca menos que su instante.
 */
export function instanteDelFotograma(n: number, fps: number, anticipacion: number): number {
  return (n + TOLERANCIA) / fps - anticipacion;
}

/** Fotogramas desde `-anticipacion` hasta `duracion`, los dos incluidos. */
export function contarFotogramas(duracion: number, fps: number, anticipacion: number): number {
  return Math.floor((duracion + anticipacion) * fps + TOLERANCIA) + 1;
}

/** Bits por segundo que se piden al codificador. */
export function tasaDeBits({ alto, fps }: Formato): number {
  if (alto === 720) return fps === 30 ? 5_000_000 : 7_500_000;
  return fps === 30 ? 8_000_000 : 12_000_000;
}
