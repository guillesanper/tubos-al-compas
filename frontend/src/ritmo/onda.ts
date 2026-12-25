/** Dibujo de la forma de onda y de la cuadrícula. Sin React y sin estado. */

import type { Escena } from "../puente/contratos";

export interface DatosOnda {
  /** Mínimo y máximo de cada tramo, seguidos, de -128 a 127. */
  extremos: Int8Array;
  tramosPorSegundo: number;
  /** El mayor valor de toda la canción. Una que suena floja se ve igual de alta. */
  pico: number;
}

export function crearOnda(extremos: Int8Array, tramosPorSegundo: number): DatosOnda {
  const pico = extremos.reduce((mayor, valor) => Math.max(mayor, Math.abs(valor)), 1);
  return { extremos, tramosPorSegundo, pico };
}

/** Trozo de la canción que se ve, en segundos. */
export interface Vista {
  desde: number;
  ancho: number;
}

/** Con menos no se vería mejor: cada tramo ocupa ya varios píxeles. */
export const ANCHO_MINIMO = 2;

const COLORES = {
  papel: "#ffffff",
  onda: "#7f98a1",
  pulso: "#dbe3e6",
  compas: "#17303a",
  primero: "#a3242f",
};
/** Separación mínima, en píxeles de CSS, para dibujar líneas y números. */
const ENTRE_PULSOS = 12;
const ENTRE_COMPASES = 5;
const ENTRE_NUMEROS = 34;

/** La misma vista sin salirse de la canción. */
export function encajar({ desde, ancho }: Vista, duracion: number): Vista {
  const justo = Math.min(duracion, Math.max(ANCHO_MINIMO, ancho));
  return { desde: Math.max(0, Math.min(duracion - justo, desde)), ancho: justo };
}

/** Acerca o aleja dejando `t` donde está o, si no se veía, en el centro. */
export function ampliar(vista: Vista, factor: number, t: number, duracion: number): Vista {
  const { ancho } = encajar({ desde: 0, ancho: vista.ancho / factor }, duracion);
  const parte = (t - vista.desde) / vista.ancho;
  const sitio = parte >= 0 && parte <= 1 ? parte : 0.5;
  return encajar({ desde: t - sitio * ancho, ancho }, duracion);
}

/** Si `t` ha salido de la vista, pasa la página para que se vea. */
export function seguir(vista: Vista, t: number, duracion: number): Vista {
  if (t >= vista.desde && t <= vista.desde + vista.ancho) return vista;
  return encajar({ desde: t - vista.ancho * 0.1, ancho: vista.ancho }, duracion);
}

/** Extremos de lo que cae en cada columna de píxeles. Ningún golpe se pierde al alejar. */
export function extremosPorColumna(onda: DatosOnda, vista: Vista, columnas: number): Int8Array {
  const { extremos, tramosPorSegundo } = onda;
  const tramos = extremos.length / 2;
  const salida = new Int8Array(columnas * 2);
  const porColumna = (vista.ancho * tramosPorSegundo) / columnas;
  const inicio = vista.desde * tramosPorSegundo;
  for (let x = 0; x < columnas; x++) {
    const primero = Math.floor(inicio + x * porColumna);
    const ultimo = Math.min(tramos, Math.max(primero + 1, Math.ceil(inicio + (x + 1) * porColumna)));
    let minimo = 0;
    let maximo = 0;
    for (let i = primero; i < ultimo; i++) {
      minimo = Math.min(minimo, extremos[2 * i]!);
      maximo = Math.max(maximo, extremos[2 * i + 1]!);
    }
    salida[2 * x] = minimo;
    salida[2 * x + 1] = maximo;
  }
  return salida;
}

/** `escala` son los píxeles reales que hay en cada píxel de CSS. */
export function dibujarOnda(
  contexto: CanvasRenderingContext2D,
  onda: DatosOnda,
  { pulsos, compases }: Pick<Escena, "pulsos" | "compases">,
  vista: Vista,
  escala: number,
): void {
  const { width, height } = contexto.canvas;
  const porSegundo = width / vista.ancho;
  const enX = (t: number) => (t - vista.desde) * porSegundo;
  const seVe = ({ t }: { t: number }) => t >= vista.desde && t <= vista.desde + vista.ancho;
  const arriba = 22 * escala;
  const rayar = (t: number, color: string, grosor: number, y = arriba) => {
    contexto.fillStyle = color;
    contexto.fillRect(Math.round(enX(t) - grosor / 2), y, grosor, height - y);
  };
  const separacion = (lista: readonly { t: number }[]) =>
    lista.length > 1 ? ((lista[1]!.t - lista[0]!.t) * porSegundo) / escala : Infinity;

  contexto.fillStyle = COLORES.papel;
  contexto.fillRect(0, 0, width, height);
  if (separacion(pulsos) >= ENTRE_PULSOS) {
    for (const { t } of pulsos.filter(seVe)) rayar(t, COLORES.pulso, Math.round(2 * escala));
  }

  const centro = (height + arriba) / 2;
  const alto = (height - arriba) / 2 / onda.pico;
  const extremos = extremosPorColumna(onda, vista, width);
  contexto.fillStyle = COLORES.onda;
  for (let x = 0; x < width; x++) {
    const y = centro - extremos[2 * x + 1]! * alto;
    contexto.fillRect(x, y, 1, Math.max(1, centro - extremos[2 * x]! * alto - y));
  }

  const entreCompases = separacion(compases);
  // Un número de cada 1, 2, 4, 8…, los que quepan.
  const salto = 2 ** Math.max(0, Math.ceil(Math.log2(ENTRE_NUMEROS / entreCompases)));
  contexto.font = `600 ${12 * escala}px Lexend, sans-serif`;
  contexto.textBaseline = "middle";
  for (const { t, numero } of compases.filter(seVe)) {
    const color = numero === 1 ? COLORES.primero : COLORES.compas;
    const conNumero = (numero - 1) % salto === 0;
    if (numero === 1 || entreCompases >= ENTRE_COMPASES) {
      const grosor = Math.max(1, Math.round((numero === 1 ? 2 : 1) * escala));
      rayar(t, color, grosor, conNumero ? 0 : arriba);
    }
    if (conNumero) contexto.fillText(String(numero), enX(t) + 5 * escala, arriba / 2);
  }
}
