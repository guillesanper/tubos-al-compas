/** Reparto del lienzo. Las medidas base son las de 1920 × 1080 y se escalan. */

import type { Tubo } from "../puente/contratos";

export interface Columna {
  tubo: Tubo;
  /** Borde izquierdo del tubo. */
  x: number;
  centro: number;
}

export interface Disposicion {
  ancho: number;
  alto: number;
  /** Lo que mide un píxel de 1080p en este lienzo. */
  escala: number;
  /** Como `escala`, pero más pequeña si hay tantos tubos que tienen que estrecharse. */
  escalaTubo: number;
  margen: number;
  /** Donde aparecen los bloques. */
  yAparicion: number;
  /** Línea de golpe: el centro de la boca de los tubos. */
  yGolpe: number;
  recorrido: number;
  anchoTubo: number;
  /** Grosor del labio de la boca, a los lados. */
  labio: number;
  /** Mitad del alto de la boca, con el labio. */
  radioBoca: number;
  /** Como el hueco de la boca, para que el bloque quepa dentro. */
  anchoBloque: number;
  altoBloque: number;
  columnas: Columna[];
}

/** Con pocos tubos no ocupan todo el ancho: saldrían demasiado gordos. */
const PASO_MAXIMO = 320;
/** El paso de ocho tubos a 1080p, para el que están pensadas las medidas. */
const PASO_BASE = 240;

export function calcularDisposicion(
  ancho: number,
  alto: number,
  tubos: readonly Tubo[],
): Disposicion {
  const escala = Math.min(ancho / 1920, alto / 1080);
  const yAparicion = 136 * escala;
  const yGolpe = alto - 244 * escala;

  const cantidad = Math.max(1, tubos.length);
  const paso = Math.min(ancho / cantidad, PASO_MAXIMO * escala);
  const inicio = (ancho - paso * tubos.length) / 2;
  const escalaTubo = Math.min(escala, paso / PASO_BASE);
  const anchoTubo = paso - 10 * escalaTubo;
  const labio = 11 * escalaTubo;

  return {
    ancho,
    alto,
    escala,
    escalaTubo,
    margen: 48 * escala,
    yAparicion,
    yGolpe,
    recorrido: yGolpe - yAparicion,
    anchoTubo,
    labio,
    radioBoca: 34 * escalaTubo,
    anchoBloque: anchoTubo - 2 * labio,
    altoBloque: 112 * escalaTubo,
    columnas: tubos.map((tubo, i) => ({
      tubo,
      x: inicio + paso * (i + 0.5) - anchoTubo / 2,
      centro: inicio + paso * (i + 0.5),
    })),
  };
}
