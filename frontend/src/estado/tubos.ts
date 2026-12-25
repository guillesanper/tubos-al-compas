import { esNegra } from "../piano-roll/nombres";
import type { Escena, Tubo, TuboProyecto } from "../puente/contratos";

export type AspectoTubo = Pick<Tubo, "nombre" | "color">;

/** Nombres y colores elegidos por el usuario, según la nota MIDI del tubo. */
export type AspectoTubos = Readonly<Record<number, Partial<AspectoTubo>>>;

/** Copia de la escena con los nombres y colores elegidos. */
export function personalizar(escena: Escena, aspecto: AspectoTubos): Escena {
  return {
    ...escena,
    tubos: escena.tubos.map((tubo) => ({ ...tubo, ...aspecto[tubo.midi] })),
  };
}

/** Como se guarda en un proyecto. */
export function describirAspecto(aspecto: AspectoTubos): TuboProyecto[] {
  return Object.entries(aspecto).map(([midi, { nombre, color }]) => ({
    midi: Number(midi),
    nombre: nombre ?? null,
    color: color ?? null,
  }));
}

export function leerAspecto(tubos: readonly TuboProyecto[]): AspectoTubos {
  return Object.fromEntries(
    tubos.map(({ midi, nombre, color }) => [
      midi,
      { ...(nombre !== null && { nombre }), ...(color !== null && { color }) },
    ]),
  );
}

/** Los tubos de partida, de Do4 a Do5. */
export const LOS_OCHO: readonly number[] = [60, 62, 64, 65, 67, 69, 71, 72];

/** Los que se pueden tener, de Do3 a Do6. */
export const TUBO_MAS_GRAVE = 48;
export const TUBO_MAS_AGUDO = 84;
export const TODOS_LOS_TUBOS: readonly number[] = Array.from(
  { length: TUBO_MAS_AGUDO - TUBO_MAS_GRAVE + 1 },
  (_, i) => TUBO_MAS_GRAVE + i,
);

export const mismosTubos = (unos: readonly number[], otros: readonly number[]): boolean =>
  unos.length === otros.length && unos.every((midi) => otros.includes(midi));

const juntar = (unos: readonly number[], otros: readonly number[]) => [
  ...new Set([...unos, ...otros]),
];

/** Los sostenidos que quedan entre el más grave y el más agudo de los que hay. */
export function conSostenidos(tubos: readonly number[]): readonly number[] {
  const [grave, agudo] = [Math.min(...tubos), Math.max(...tubos)];
  const entre = TODOS_LOS_TUBOS.filter((midi) => esNegra(midi) && midi > grave && midi < agudo);
  return juntar(tubos, entre);
}

/** Las notas naturales de Do3 a Do4 o de Do5 a Do6. */
export function conOctava(tubos: readonly number[], cual: "grave" | "aguda"): readonly number[] {
  const salto = cual === "grave" ? -12 : 12;
  return juntar(
    tubos,
    LOS_OCHO.map((midi) => midi + salto),
  );
}
