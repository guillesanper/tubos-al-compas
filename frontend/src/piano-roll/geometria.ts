/** Dónde está cada cosa en el piano roll, en píxeles de CSS. */

import type { Nota, Ritmo } from "../puente/contratos";
import { aSegundos, aTicks } from "../ritmo/cuentas";
import type { Vista } from "../ritmo/onda";
import type { Limites, Notas } from "./edicion";

export const ANCHO_TECLADO = 56;
export const ALTO_REGLA = 40;
export const ALTO_FILA = 18;
/** Las teclas de un piano. */
export const MIDI_MINIMO = 21;
export const MIDI_MAXIMO = 108;
/** Zona del final de una nota desde la que se alarga. */
const BORDE = 7;

export interface Plano {
  ancho: number;
  alto: number;
  vista: Vista;
  /** La nota de la fila de arriba, tal como suena. */
  arriba: number;
  ritmo: Ritmo;
  /** Lo que hay que sumar a una nota escrita para saber cómo suena. */
  semitonos: number;
  /** La del audio. */
  duracion: number;
}

/** Compases o pulsos enteros que se repiten, en ticks. */
export interface Trozo {
  inicio: number;
  fin: number;
}

/** Un punto del lienzo: hacia la derecha y hacia abajo. */
export type Punto = readonly [number, number];

export type Lugar =
  | { zona: "teclado"; midi: number }
  | { zona: "regla"; t: number }
  | { zona: "nota"; nota: Nota; borde: boolean; t: number; midi: number }
  | { zona: "vacio"; t: number; midi: number };

export const enX = ({ vista, ancho }: Plano, t: number) =>
  ANCHO_TECLADO + ((t - vista.desde) / vista.ancho) * (ancho - ANCHO_TECLADO);

export const enT = ({ vista, ancho }: Plano, x: number) =>
  vista.desde + ((x - ANCHO_TECLADO) / (ancho - ANCHO_TECLADO)) * vista.ancho;

export const enY = ({ arriba }: Plano, midi: number) => ALTO_REGLA + (arriba - midi) * ALTO_FILA;

/** La nota de la fila que está a esa altura, tal como suena. */
export const enMidi = ({ arriba }: Plano, y: number) =>
  Math.min(
    MIDI_MAXIMO,
    Math.max(MIDI_MINIMO, arriba - Math.floor((y - ALTO_REGLA) / ALTO_FILA)),
  );

export const filasVisibles = (alto: number) => Math.floor((alto - ALTO_REGLA) / ALTO_FILA);

/** Dónde puede empezar una nota escrita. */
export function limitesDe({
  ritmo,
  duracion,
  semitonos,
}: Pick<Plano, "ritmo" | "duracion" | "semitonos">): Limites {
  return {
    // Con el margen, un tick que cae justo en el segundo 0 no se pierde al redondear.
    tick: [Math.ceil(aTicks(ritmo, 0) - 1e-6), Math.ceil(aTicks(ritmo, duracion) - 1e-6) - 1],
    midi: [MIDI_MINIMO - semitonos, MIDI_MAXIMO - semitonos],
  };
}

/** La fila de arriba más cercana a la pedida sin salirse del teclado. */
export function acotarArriba(arriba: number, alto: number): number {
  return Math.min(MIDI_MAXIMO, Math.max(MIDI_MINIMO + filasVisibles(alto) - 1, arriba));
}

export function marcoDeNota(plano: Plano, nota: Nota) {
  const x = enX(plano, aSegundos(plano.ritmo, nota.tick));
  const fin = enX(plano, aSegundos(plano.ritmo, nota.tick + nota.duracion));
  return { x, y: enY(plano, nota.midi + plano.semitonos), ancho: Math.max(4, fin - x) };
}

/** Qué hay en ese punto. La nota se da tal como está escrita, y `midi`, tal como suena. */
export function mirar(plano: Plano, notas: Notas, x: number, y: number): Lugar {
  const midi = enMidi(plano, y);
  if (y < ALTO_REGLA) return { zona: "regla", t: Math.max(plano.vista.desde, enT(plano, x)) };
  if (x < ANCHO_TECLADO) return { zona: "teclado", midi };
  const t = enT(plano, x);
  // La última es la que se ve encima.
  const nota = notas.findLast((candidata) => {
    if (candidata.midi + plano.semitonos !== midi) return false;
    const marco = marcoDeNota(plano, candidata);
    return x >= marco.x && x < marco.x + marco.ancho;
  });
  if (!nota) return { zona: "vacio", t, midi };
  const marco = marcoDeNota(plano, nota);
  // En una muy estrecha no hay sitio para el borde: se mueve.
  const borde = marco.ancho >= 2.5 * BORDE && x >= marco.x + marco.ancho - BORDE;
  return { zona: "nota", nota, borde, t, midi };
}

/** Notas que toca el rectángulo entre dos puntos. */
export function dentroDe(
  plano: Plano,
  notas: Notas,
  [xa, ya]: Punto,
  [xb, yb]: Punto,
): Nota[] {
  const [izquierda, derecha] = [Math.min(xa, xb), Math.max(xa, xb)];
  const [arriba, abajo] = [Math.min(ya, yb), Math.max(ya, yb)];
  return notas.filter((nota) => {
    const { x, y, ancho } = marcoDeNota(plano, nota);
    return x < derecha && x + ancho > izquierda && y < abajo && y + ALTO_FILA > arriba;
  });
}
