/**
 * Cambios sobre las notas. Cada función da una lista nueva y no toca la que recibe.
 *
 * Una nota no cambia nunca: al moverla se sustituye por otra. Por eso la selección es el
 * conjunto de las propias notas, y deshacer es volver a una lista anterior.
 */

import type { Nota } from "../puente/contratos";

export type Notas = readonly Nota[];
export type Seleccion = ReadonlySet<Nota>;

export interface Edicion {
  notas: Notas;
  seleccion: Seleccion;
}

/** Donde puede empezar una nota: dentro del audio y del teclado. Los dos extremos valen. */
export interface Limites {
  tick: readonly [number, number];
  midi: readonly [number, number];
}

const ordenar = (a: Nota, b: Nota) => a.tick - b.tick || a.midi - b.midi;
const sitio = ({ tick, midi }: Nota) => `${tick}/${midi}`;
const acotar = (valor: number, [minimo, maximo]: readonly [number, number]) =>
  Math.min(maximo, Math.max(minimo, valor));

/** Añade notas. Si caen justo donde había otra, la sustituyen. */
export function anadir(notas: Notas, nuevas: Notas): Edicion {
  const porSitio = new Map(nuevas.map((nota) => [sitio(nota), nota]));
  const quedan = notas.filter((nota) => !porSitio.has(sitio(nota)));
  const puestas = [...porSitio.values()];
  return { notas: [...quedan, ...puestas].sort(ordenar), seleccion: new Set(puestas) };
}

function sustituir(notas: Notas, seleccion: Seleccion, cambio: (nota: Nota) => Nota): Edicion {
  const quedan = notas.filter((nota) => !seleccion.has(nota));
  return anadir(quedan, notas.filter((nota) => seleccion.has(nota)).map(cambio));
}

/** Mueve la selección entera. Al llegar a un límite se para sin deformarse. */
export function mover(
  { notas, seleccion }: Edicion,
  ticks: number,
  semitonos: number,
  limites: Limites,
): Edicion {
  if (!seleccion.size) return { notas, seleccion };
  const elegidas = [...seleccion];
  const margen = (campo: "tick" | "midi") => {
    const valores = elegidas.map((nota) => nota[campo]);
    const [minimo, maximo] = limites[campo];
    // Una nota que ya esté fuera, por haber movido el compás 1, no impide mover las demás.
    return [
      Math.min(0, minimo - Math.min(...valores)),
      Math.max(0, maximo - Math.max(...valores)),
    ] as const;
  };
  const dTick = acotar(ticks, margen("tick"));
  const dMidi = acotar(semitonos, margen("midi"));
  if (!dTick && !dMidi) return { notas, seleccion };
  return sustituir(notas, seleccion, (nota) => ({
    ...nota,
    tick: nota.tick + dTick,
    midi: nota.midi + dMidi,
  }));
}

/** Alarga o acorta la selección. Ninguna queda por debajo de `minima`, salvo que ya lo esté. */
export function alargar({ notas, seleccion }: Edicion, ticks: number, minima: number): Edicion {
  const nueva = ({ duracion }: Nota) => Math.max(Math.min(minima, duracion), duracion + ticks);
  if ([...seleccion].every((nota) => nueva(nota) === nota.duracion)) return { notas, seleccion };
  return sustituir(notas, seleccion, (nota) => ({ ...nota, duracion: nueva(nota) }));
}

export function borrar({ notas, seleccion }: Edicion): Edicion {
  return { notas: notas.filter((nota) => !seleccion.has(nota)), seleccion: new Set() };
}

/** Pone una copia de `bloque` empezando en `tick`. Lo que no quepa se queda fuera. */
export function pegar(notas: Notas, bloque: Notas, tick: number, limites: Limites): Edicion {
  const inicio = Math.min(...bloque.map((nota) => nota.tick));
  const copias = bloque
    .map((nota) => ({ ...nota, tick: nota.tick - inicio + tick }))
    .filter((nota) => nota.tick >= limites.tick[0] && nota.tick <= limites.tick[1]);
  return anadir(notas, copias);
}

/** Dónde acaba la última nota del bloque. */
export function final(bloque: Iterable<Nota>): number {
  return Math.max(...[...bloque].map(({ tick, duracion }) => tick + duracion));
}
