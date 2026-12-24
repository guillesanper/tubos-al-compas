/**
 * Fórmulas del movimiento. Todo sale de `t`, en segundos: no se guarda nada
 * entre fotogramas. `anticipacion` es el tiempo que un bloque tarda en caer.
 */

/** Segundos que dura el destello del tubo después de cada golpe. */
export const DURACION_DESTELLO = 0.3;

export function aparicion(tGolpe: number, anticipacion: number): number {
  return tGolpe - anticipacion;
}

export function desaparicion(tGolpe: number): number {
  return tGolpe + DURACION_DESTELLO;
}

export function esVisible(tGolpe: number, t: number, anticipacion: number): boolean {
  return t >= aparicion(tGolpe, anticipacion) && t < desaparicion(tGolpe);
}

/** Altura del borde inferior de un bloque. En `tGolpe` toca la línea de golpe. */
export function bordeInferior(
  tGolpe: number,
  t: number,
  anticipacion: number,
  yGolpe: number,
  recorrido: number,
): number {
  const velocidad = recorrido / anticipacion;
  return yGolpe - velocidad * (tGolpe - t);
}

/** De 1, en el instante del golpe, a 0 cuando se apaga. Antes del golpe es 0. */
export function intensidadDestello(tGolpe: number, t: number): number {
  if (t < tGolpe || t >= desaparicion(tGolpe)) return 0;
  return 1 - (t - tGolpe) / DURACION_DESTELLO;
}

/** Parte de la canción ya recorrida, entre 0 y 1. */
export function progreso(t: number, duracion: number): number {
  if (duracion <= 0) return 0;
  return Math.min(1, Math.max(0, t / duracion));
}
