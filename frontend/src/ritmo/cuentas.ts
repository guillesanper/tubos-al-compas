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
