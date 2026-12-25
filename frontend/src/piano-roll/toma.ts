/** Pasar a la cuadrícula lo que se ha grabado tocando. */

import type { Nota } from "../puente/contratos";
import type { Limites, Notas } from "./edicion";
import type { Trozo } from "./geometria";

const acotar = (valor: number, minimo: number, maximo: number) =>
  Math.min(maximo, Math.max(minimo, valor));

/**
 * Las notas de la toma, con ticks enteros y en su línea de la rejilla. En un trozo que se
 * repite, lo que se adelanta al final de una vuelta es del principio de la siguiente.
 */
export function ajustarToma(
  toma: Notas,
  rejilla: number,
  limites: Limites,
  trozo: Trozo | null,
): Nota[] {
  const [primero, ultimo] = limites.tick;
  const redondear = (ticks: number) => Math.round(ticks / rejilla) * rejilla + 0;
  const ajustadas = toma.map((nota) => {
    let tick = redondear(nota.tick);
    if (trozo && (tick < trozo.inicio || tick >= trozo.fin)) tick = trozo.inicio;
    tick = Math.max(primero, tick);
    const fin = trozo ? trozo.fin : ultimo + 1;
    const cabe = Math.max(1, fin - tick);
    return { ...nota, tick, duracion: acotar(redondear(nota.duracion), Math.min(rejilla, cabe), cabe) };
  });
  // Si se toca otra vez la misma nota, la anterior termina ahí.
  return ajustadas
    .filter(({ tick }) => tick <= ultimo)
    .map((nota) => {
      const siguiente = Math.min(
        ...ajustadas.filter((o) => o.midi === nota.midi && o.tick > nota.tick).map((o) => o.tick),
      );
      return { ...nota, duracion: Math.min(nota.duracion, siguiente - nota.tick) };
    });
}
