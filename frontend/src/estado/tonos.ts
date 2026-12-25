/** En qué tono caben mejor las notas en los tubos que hay. */

import type { Notas } from "../piano-roll/edicion";
import { TUBO_MAS_AGUDO, TUBO_MAS_GRAVE } from "./tubos";
import { SEMITONOS_MAXIMOS } from "./transporte";

export interface Tono {
  /** Respecto a la canción original. */
  semitonos: number;
  /** Cuántas notas tienen tubo. */
  caben: number;
}

export function contarLasQueCaben(
  notas: Notas,
  tubos: readonly number[],
  semitonos: number,
): number {
  const hay = new Set(tubos);
  return notas.filter(({ midi }) => hay.has(midi + semitonos)).length;
}

/** Todos los transportes posibles, del más grave al más agudo. */
export function probarTonos(notas: Notas, tubos: readonly number[]): Tono[] {
  return Array.from({ length: 2 * SEMITONOS_MAXIMOS + 1 }, (_, i) => {
    const semitonos = i - SEMITONOS_MAXIMOS;
    return { semitonos, caben: contarLasQueCaben(notas, tubos, semitonos) };
  });
}

/** En el que caben más. Si hay varios, el que menos cambia la canción; a igualdad, hacia arriba. */
export function mejorTono(tonos: readonly Tono[]): Tono {
  return tonos.toSorted(
    (a, b) =>
      b.caben - a.caben ||
      Math.abs(a.semitonos) - Math.abs(b.semitonos) ||
      b.semitonos - a.semitonos,
  )[0]!;
}

/** Los tubos que habría que añadir para las notas que ahora no tienen. */
export function tubosQueFaltan(
  notas: Notas,
  tubos: readonly number[],
  semitonos: number,
): number[] {
  const suenan = new Set(notas.map(({ midi }) => midi + semitonos));
  return [...suenan]
    .filter((midi) => midi >= TUBO_MAS_GRAVE && midi <= TUBO_MAS_AGUDO && !tubos.includes(midi))
    .toSorted((a, b) => a - b);
}

/** Los que se golpean alguna vez. */
export function tubosQueSeUsan(
  notas: Notas,
  tubos: readonly number[],
  semitonos: number,
): number[] {
  const suenan = new Set(notas.map(({ midi }) => midi + semitonos));
  return tubos.filter((midi) => suenan.has(midi));
}
