/** Lo que se hace arrastrando con el ratón. Nada se guarda hasta que se suelta el botón. */

import type { Nota } from "../puente/contratos";
import { aTicks } from "../ritmo/cuentas";
import { alargar, anadir, type Edicion, mover } from "./edicion";
import { dentroDe, enMidi, enT, limitesDe, mirar, type Plano, type Punto } from "./geometria";

/** Píxeles que hay que mover el ratón para que cuente como arrastrar. */
const UMBRAL = 4;
/** Lo que dura una nota nueva sin rejilla. */
export const DURACION_LIBRE = 240;

interface Comun {
  punto: Punto;
  arrastrando: boolean;
  /** Las notas antes de empezar. */
  inicial: Edicion;
  /** Cómo quedan ahora. */
  edicion: Edicion;
  /** Lo que se guarda si se suelta aquí. */
  alSoltar: Edicion;
  rejilla: number;
}

export type Gesto = Comun &
  (
    | { tipo: "nada" }
    | { tipo: "crear"; nota: Nota }
    | { tipo: "mover" | "alargar"; nota: Nota }
    | { tipo: "elegir"; rectangulo: readonly [Punto, Punto] }
  );

/** `varias` es añadir a lo que ya está elegido, con Mayúsculas o Ctrl. */
export function empezar(
  plano: Plano,
  inicial: Edicion,
  rejilla: number,
  punto: Punto,
  varias: boolean,
): Gesto | null {
  const { notas, seleccion } = inicial;
  const lugar = mirar(plano, notas, ...punto);
  const comun = { punto, arrastrando: false, inicial, rejilla };
  const con = (edicion: Edicion, alSoltar = edicion) => ({ ...comun, edicion, alSoltar });

  if (lugar.zona === "nota") {
    const { nota, borde } = lugar;
    if (varias) {
      const otra = new Set(seleccion);
      if (!otra.delete(nota)) otra.add(nota);
      return { ...con({ notas, seleccion: otra }), tipo: "nada" };
    }
    const sola = { notas, seleccion: new Set([nota]) };
    // De varias elegidas se arrastran todas, pero un clic se queda con una.
    const elegida = seleccion.has(nota) ? inicial : sola;
    return { ...con(elegida, sola), inicial: elegida, tipo: borde ? "alargar" : "mover", nota };
  }
  if (lugar.zona !== "vacio") return null;
  if (varias) return { ...con(inicial), tipo: "elegir", rectangulo: [punto, punto] };

  const limites = limitesDe(plano);
  // El margen evita que un clic justo en una línea caiga en el hueco anterior.
  const tick = Math.floor(aTicks(plano.ritmo, lugar.t) / rejilla + 1e-6) * rejilla + 0;
  if (tick < limites.tick[0] || tick > limites.tick[1]) return null;
  const duracion = rejilla === 1 ? DURACION_LIBRE : rejilla;
  const nota = { tick, duracion, midi: lugar.midi - plano.semitonos };
  return { ...con(anadir(notas, [nota])), tipo: "crear", nota };
}

export function continuar(gesto: Gesto, plano: Plano, punto: Punto): Gesto {
  const [x, y] = punto;
  const lejos = Math.hypot(x - gesto.punto[0], y - gesto.punto[1]) >= UMBRAL;
  if (gesto.tipo === "nada" || !(gesto.arrastrando || lejos)) return gesto;
  const { inicial, rejilla } = gesto;
  const con = (edicion: Edicion) => ({ arrastrando: true, edicion, alSoltar: edicion });
  const donde = aTicks(plano.ritmo, enT(plano, x));
  const recorrido = donde - aTicks(plano.ritmo, enT(plano, gesto.punto[0]));

  if (gesto.tipo === "elegir") {
    const tocadas = dentroDe(plano, inicial.notas, gesto.punto, punto);
    const seleccion = new Set([...inicial.seleccion, ...tocadas]);
    return { ...gesto, ...con({ ...inicial, seleccion }), rectangulo: [gesto.punto, punto] };
  }
  const { nota } = gesto;
  if (gesto.tipo === "crear") {
    const fin = Math.ceil(donde / rejilla) * rejilla;
    const larga = { ...nota, duracion: Math.max(nota.duracion, fin - nota.tick) };
    return { ...gesto, ...con(anadir(inicial.notas, [larga])) };
  }
  if (gesto.tipo === "alargar") {
    const minima = rejilla === 1 ? 1 : rejilla;
    const cambio = encajarEn(nota.tick + nota.duracion, recorrido, rejilla);
    return { ...gesto, ...con(alargar(inicial, cambio, minima)) };
  }
  const limites = limitesDe(plano);
  const semitonos = enMidi(plano, y) - enMidi(plano, gesto.punto[1]);
  const cambio = encajarEn(nota.tick, recorrido, rejilla);
  return { ...gesto, ...con(mover(inicial, cambio, semitonos, limites)) };
}

/** Cuánto se mueve un tick para acabar en la rejilla. Con un recorrido corto, nada. */
function encajarEn(tick: number, recorrido: number, rejilla: number): number {
  if (Math.abs(recorrido) < rejilla / 2) return 0;
  return Math.round((tick + recorrido) / rejilla) * rejilla - tick;
}
