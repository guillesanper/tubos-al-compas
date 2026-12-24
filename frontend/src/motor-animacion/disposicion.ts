/** Reparto del lienzo. Las medidas base son las de 1920 × 1080 y se escalan. */

import type { Tubo } from "../puente/contratos";

export interface Columna {
  tubo: Tubo;
  /** Borde izquierdo del tubo y de sus bloques. */
  x: number;
  /** Desde la línea de golpe hacia abajo. */
  largo: number;
}

export interface Disposicion {
  ancho: number;
  alto: number;
  /** Lo que mide un píxel de 1080p en este lienzo. */
  escala: number;
  margen: number;
  /** Donde aparecen los bloques. */
  yAparicion: number;
  /** Línea de golpe: el borde superior de todos los tubos. */
  yGolpe: number;
  recorrido: number;
  anchoTubo: number;
  altoBloque: number;
  columnas: Columna[];
}

export function calcularDisposicion(
  ancho: number,
  alto: number,
  tubos: readonly Tubo[],
): Disposicion {
  const escala = Math.min(ancho / 1920, alto / 1080);
  const margen = 48 * escala;
  const yAparicion = 136 * escala;
  const util = alto - yAparicion - margen;
  const recorrido = util * 0.56;
  const yGolpe = yAparicion + recorrido;

  // A los lados queda sitio para el número de compás.
  const margenTubos = 120 * escala;
  const paso = (ancho - 2 * margenTubos) / Math.max(1, tubos.length);
  const anchoTubo = Math.min(paso * 0.68, 180 * escala);
  const mayor = Math.max(...tubos.map((tubo) => tubo.longitud));

  return {
    ancho,
    alto,
    escala,
    margen,
    yAparicion,
    yGolpe,
    recorrido,
    anchoTubo,
    altoBloque: 68 * escala,
    columnas: tubos.map((tubo, i) => ({
      tubo,
      x: margenTubos + paso * (i + 0.5) - anchoTubo / 2,
      largo: ((util - recorrido) * tubo.longitud) / mayor,
    })),
  };
}
