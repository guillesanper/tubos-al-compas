/** El piano en las teclas del ordenador. */

/**
 * Semitonos desde el Do de la izquierda, según el sitio de la tecla y no su letra: la fila de
 * en medio son las blancas y la de arriba, las negras.
 */
const TECLAS: Readonly<Record<string, readonly [semitonos: number, letra: string]>> = {
  KeyA: [0, "A"],
  KeyW: [1, "W"],
  KeyS: [2, "S"],
  KeyE: [3, "E"],
  KeyD: [4, "D"],
  KeyF: [5, "F"],
  KeyT: [6, "T"],
  KeyG: [7, "G"],
  KeyY: [8, "Y"],
  KeyH: [9, "H"],
  KeyU: [10, "U"],
  KeyJ: [11, "J"],
  KeyK: [12, "K"],
  KeyO: [13, "O"],
  KeyL: [14, "L"],
  KeyP: [15, "P"],
  Semicolon: [16, "Ñ"],
};

/** Cambian el piano de octava. */
export const OCTAVAS: Readonly<Record<string, number>> = { KeyZ: -1, KeyX: 1 };

/** Notas MIDI del Do de la izquierda. */
export const BASE_INICIAL = 60;
export const BASE_MINIMA = 24;
export const BASE_MAXIMA = 84;

/** La nota de esa tecla, o nada si no es del piano. */
export function notaDeTecla(codigo: string, base: number): number | undefined {
  const tecla = TECLAS[codigo];
  return tecla && base + tecla[0];
}

/** Qué letra toca cada nota. */
export function letrasDesde(base: number): ReadonlyMap<number, string> {
  return new Map(Object.values(TECLAS).map(([semitonos, letra]) => [base + semitonos, letra]));
}
