/**
 * Cómo avanza la canción mientras suena: a qué velocidad y, si se repite un trozo, cuándo
 * vuelve al principio.
 *
 * Cada momento se calcula siempre desde el origen, no desde la vuelta anterior: por muchas
 * que se den, los errores no se acumulan.
 */

/** Trozo de la canción que se repite, en segundos. */
export interface Tramo {
  inicio: number;
  fin: number;
}

export class Recorrido {
  /** Momento del reloj del audio en el que se empieza, y en qué instante de la canción. */
  readonly comienzo: number;
  readonly desde: number;
  readonly velocidad: number;
  readonly tramo: Tramo | null;

  /** Si hay `tramo`, `desde` tiene que estar dentro. */
  constructor(comienzo: number, desde: number, velocidad = 1, tramo: Tramo | null = null) {
    this.comienzo = comienzo;
    this.desde = desde;
    this.velocidad = velocidad;
    this.tramo = tramo;
  }

  /** Segundos de reloj que dura cada vuelta. */
  get #periodo(): number {
    return this.tramo ? (this.tramo.fin - this.tramo.inicio) / this.velocidad : Infinity;
  }

  /** Cuándo suena un instante de la canción en esa vuelta. La primera es la 0. */
  momento(t: number, vuelta = 0): number {
    const primero = this.comienzo + (t - this.desde) / this.velocidad;
    return vuelta === 0 ? primero : primero + vuelta * this.#periodo;
  }

  vuelta(momento: number): number {
    if (!this.tramo) return 0;
    return Math.max(0, Math.floor((momento - this.momento(this.tramo.inicio)) / this.#periodo));
  }

  /** Qué instante de la canción suena en ese momento. */
  instante(momento: number): number {
    const vuelta = this.vuelta(momento);
    const pasado = vuelta === 0 ? 0 : vuelta * this.#periodo;
    return this.desde + (momento - this.comienzo - pasado) * this.velocidad;
  }

  /** Todas las veces que suena un instante entre dos momentos. El último no cuenta. */
  momentos(t: number, desde: number, hasta: number): number[] {
    const { tramo } = this;
    if (tramo && (t < tramo.inicio || t >= tramo.fin)) return [];
    const salida = [];
    const primera = tramo ? Math.max(0, this.vuelta(desde) - 1) : 0;
    for (let vuelta = primera; ; vuelta++) {
      const momento = this.momento(t, vuelta);
      if (momento >= hasta) break;
      if (momento >= desde) salida.push(momento);
      if (!tramo) break;
    }
    return salida;
  }
}
