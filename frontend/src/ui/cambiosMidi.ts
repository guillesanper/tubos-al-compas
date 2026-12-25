/** Lo que se dice de un archivo MIDI. Nada se descarta ni se cambia sin contarlo. */

import type { Cambios } from "../estado/midi";
import { nombrar } from "../piano-roll/nombres";
import type { MidiGuardado, MidiLeido, PistaMidi, Ritmo } from "../puente/contratos";

export const contarNotas = (cuantas: number) => `${cuantas} ${cuantas === 1 ? "nota" : "notas"}`;

/** Según haya una o más. */
const frase = (cuantas: number, una: string, varias: string) =>
  cuantas === 0 ? [] : [cuantas === 1 ? una : `${cuantas} ${varias}`];

export function describirCambios(cambios: Cambios): string[] {
  return [
    ...frase(
      cambios.fuera_de_la_cancion,
      "1 nota empieza fuera de la canción y no se importa.",
      "notas empiezan fuera de la canción y no se importan.",
    ),
    ...frase(
      cambios.fuera_del_piano,
      "1 nota es más grave o más aguda que un piano y no se importa.",
      "notas son más graves o más agudas que un piano y no se importan.",
    ),
    ...frase(
      cambios.percusion,
      "1 golpe de percusión no se importa.",
      "golpes de percusión no se importan.",
    ),
    ...frase(
      cambios.repetidas,
      "1 nota está repetida en el mismo sitio y no se importa.",
      "notas están repetidas en el mismo sitio y no se importan.",
    ),
    ...frase(
      cambios.sin_final,
      "1 nota no tiene final en el archivo, y se le da la duración de una negra.",
      "notas no tienen final en el archivo, y se les da la duración de una negra.",
    ),
    ...frase(
      cambios.ajustadas,
      "1 nota se mueve o cambia de duración una milésima de negra como mucho.",
      "notas se mueven o cambian de duración una milésima de negra como mucho.",
    ),
    ...frase(
      cambios.pisadas,
      "1 nota sustituye a otra que ya había en el mismo sitio.",
      "notas sustituyen a otras que ya había en el mismo sitio.",
    ),
  ];
}

export function describirPista({ canal, notas, grave, agudo, cabe }: PistaMidi, maximo: number) {
  const partes = canal === null ? [] : [`canal ${canal}`];
  if (grave === null || agudo === null) return [...partes, "solo percusión"].join(", ");
  partes.push(contarNotas(notas));
  if (!cabe) partes.push(`y se admiten ${maximo}`);
  else partes.push(grave === agudo ? nombrar(grave) : `de ${nombrar(grave)} a ${nombrar(agudo)}`);
  return partes.join(", ");
}

/** Lo que tiene el archivo y no se usa: su tempo y su compás. */
export function describirRitmo({ tempos, compases }: MidiLeido, ritmo: Ritmo): string[] {
  const propio = `${ritmo.numerador}/${ritmo.denominador}`;
  const otros = compases.some((compas) => compas !== propio);
  return [
    ...(tempos > 1 ? [`El archivo tiene ${tempos} tempos distintos, y no se usa ninguno.`] : []),
    ...(otros
      ? [
          `El archivo está en ${enLista(compases)} y tu canción, en ${propio}: las notas no caen en los mismos compases.`,
        ]
      : []),
  ];
}

function enLista(compases: readonly string[]): string {
  if (compases.length > 4) return `${compases.length} compases distintos`;
  return new Intl.ListFormat("es").format(compases);
}

export function describirExportado({ fuera, compases_previos }: MidiGuardado): string[] {
  return [
    ...frase(
      fuera,
      "1 nota no cabe en un archivo MIDI y no está.",
      "notas no caben en un archivo MIDI y no están.",
    ),
    ...(compases_previos
      ? [
          `Hay notas antes del compás 1: el archivo empieza ${compases_previos === 1 ? "un compás" : `${compases_previos} compases`} antes. La marca «Compás 1» dice dónde está el tuyo.`,
        ]
      : []),
  ];
}
