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
