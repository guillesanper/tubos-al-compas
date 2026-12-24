import type { Escena, Tubo } from "../puente/contratos";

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
