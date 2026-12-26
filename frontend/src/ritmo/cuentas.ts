/** Cuentas del ritmo que hacen falta mientras se marca. Las de la cuadrícula las hace Python. */

import type { Ritmo } from "../puente/contratos";

export type TipoCompas = Pick<Ritmo, "numerador" | "denominador">;

export const COMPASES: readonly TipoCompas[] = [
  { numerador: 2, denominador: 4 },
  { numerador: 3, denominador: 4 },
  { numerador: 4, denominador: 4 },
  { numerador: 6, denominador: 8 },
];

/** Pulsos por minuto que se admiten. */
export const TEMPO_MINIMO = 20;
export const TEMPO_MAXIMO = 300;

/** Lo que se equivoca quien marca el ritmo a mano, en tanto por uno. */
export const MARGEN_A_MANO = 0.015;

/** Más de esto sin pulsar, en milisegundos, y se empieza de nuevo. */
const PAUSA_MAXIMA = 60_000 / TEMPO_MINIMO;
export const PULSACIONES_MINIMAS = 4;

/** Negras que dura un pulso. En 6/8 es la negra con puntillo. */
const negrasPorPulso = ({ denominador }: TipoCompas) => (denominador === 8 ? 1.5 : 1);

export function pulsosPorMinuto(ritmo: Ritmo): number {
  return ritmo.negras_por_minuto / negrasPorPulso(ritmo);
}

export function negrasPorMinuto(pulsos: number, tipo: TipoCompas): number {
  return pulsos * negrasPorPulso(tipo);
}

/** Si suenan igual. El margen no cuenta. */
export function mismoRitmo(uno: Ritmo, otro: Ritmo): boolean {
  return (
    Math.abs(uno.negras_por_minuto - otro.negras_por_minuto) < 1e-6 &&
    Math.abs(uno.compas_1 - otro.compas_1) < 1e-6 &&
    uno.numerador === otro.numerador &&
    uno.denominador === otro.denominador
  );
}

/** El ritmo con el tempo multiplicado, o nulo si se sale de lo que se admite. */
export function multiplicarTempo(ritmo: Ritmo, veces: number): Ritmo | null {
  const pulsos = pulsosPorMinuto(ritmo) * veces;
  if (pulsos < TEMPO_MINIMO || pulsos > TEMPO_MAXIMO) return null;
  return { ...ritmo, negras_por_minuto: ritmo.negras_por_minuto * veces };
}

/** El ritmo con el compás 1 unos pulsos más allá, o nulo si se sale de la canción. */
export function moverCompas1(ritmo: Ritmo, pulsos: number, duracion: number): Ritmo | null {
  const compas_1 = ritmo.compas_1 + (pulsos * 60) / pulsosPorMinuto(ritmo);
  return compas_1 >= 0 && compas_1 < duracion ? { ...ritmo, compas_1 } : null;
}

function segundosPorCompas(ritmo: Ritmo): number {
  return ((ritmo.numerador * 4) / ritmo.denominador) * (60 / ritmo.negras_por_minuto);
}

/**
 * Hasta qué segundo está claro a qué compás corresponde una marca. Es menos de lo que admite
 * Python, un cuarto de compás de duda, para que quien se acerque al límite no se pase.
 */
export function alcance(ritmo: Ritmo): number {
  return ritmo.compas_1 + (0.2 * segundosPorCompas(ritmo)) / ritmo.margen;
}

/** Añade una pulsación, en milisegundos, o empieza de nuevo si ha pasado mucho tiempo. */
export function anadirPulsacion(anteriores: readonly number[], instante: number): number[] {
  const ultima = anteriores.at(-1);
  return ultima !== undefined && instante - ultima < PAUSA_MAXIMA
    ? [...anteriores, instante]
    : [instante];
}

/**
 * Pulsos por minuto de unas pulsaciones, o nulo si son pocas o el tempo no se admite. Es la
 * recta que mejor pasa por todas: una pulsación a destiempo cuenta poco.
 */
export function tempoDePulsaciones(instantes: readonly number[]): number | null {
  const n = instantes.length;
  if (n < PULSACIONES_MINIMAS) return null;
  const centro = (n - 1) / 2;
  let suma = 0;
  let pesos = 0;
  instantes.forEach((instante, i) => {
    suma += (i - centro) * (instante - instantes[0]!);
    pesos += (i - centro) ** 2;
  });
  const tempo = 60_000 / (suma / pesos);
  return tempo >= TEMPO_MINIMO && tempo <= TEMPO_MAXIMO ? tempo : null;
}

/** Un tempo escrito, con coma o con punto, y lo que puede equivocarse según sus decimales. */
export function leerTempo(texto: string): { pulsos: number; margen: number } | null {
  const partes = /^(\d{2,3})(?:[.,](\d{1,3}))?$/.exec(texto.trim());
  if (!partes) return null;
  const decimales = partes[2]?.length ?? 0;
  const pulsos = Number(`${partes[1]}.${partes[2] ?? 0}`);
  if (pulsos < TEMPO_MINIMO || pulsos > TEMPO_MAXIMO) return null;
  return { pulsos, margen: (0.5 * 10 ** -decimales) / pulsos };
}

const TICKS_POR_NEGRA = 480;

function segundosPorTick(ritmo: Ritmo): number {
  return 60 / (ritmo.negras_por_minuto * TICKS_POR_NEGRA);
}

/** Segundo del audio en el que cae un tick, contado desde el compás 1. */
export function aSegundos(ritmo: Ritmo, tick: number): number {
  return ritmo.compas_1 + tick * segundosPorTick(ritmo);
}

/** Tick en el que cae un segundo del audio, sin redondear. */
export function aTicks(ritmo: Ritmo, t: number): number {
  return (t - ritmo.compas_1) / segundosPorTick(ritmo);
}

export function ticksPorCompas({ numerador, denominador }: TipoCompas): number {
  return (numerador * 4 * TICKS_POR_NEGRA) / denominador;
}

export function ticksPorPulso(tipo: TipoCompas): number {
  return negrasPorPulso(tipo) * TICKS_POR_NEGRA;
}
