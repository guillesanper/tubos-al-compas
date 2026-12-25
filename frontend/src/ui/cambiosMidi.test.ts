import { expect, test } from "vitest";
import type { Cambios } from "../estado/midi";
import {
  describirCambios,
  describirExportado,
  describirPista,
  describirRitmo,
} from "./cambiosMidi";

const NINGUNO: Cambios = {
  percusion: 0,
  repetidas: 0,
  sin_final: 0,
  ajustadas: 0,
  fuera_de_la_cancion: 0,
  fuera_del_piano: 0,
  pisadas: 0,
};

test("cada cambio se dice con su número, y si no hay ninguno no se dice nada", () => {
  expect(describirCambios(NINGUNO)).toEqual([]);
  for (const cual of Object.keys(NINGUNO) as (keyof Cambios)[]) {
    const [una, ...resto] = describirCambios({ ...NINGUNO, [cual]: 1 });
    expect(una).toMatch(/^1 /);
    expect(resto).toEqual([]);
    expect(describirCambios({ ...NINGUNO, [cual]: 27 })[0]).toMatch(/^27 /);
  }
});

test("describe las pistas", () => {
  const pista = { nombre: "", canal: null, notas: 12, percusion: 0, grave: 60, agudo: 73, cabe: true };
  expect(describirPista(pista, 5000)).toBe("12 notas, de Do4 a Do♯5");
  expect(describirPista({ ...pista, canal: 3, notas: 1, agudo: 60 }, 5000)).toBe("canal 3, 1 nota, Do4");
  expect(describirPista({ ...pista, notas: 6000, cabe: false }, 5000)).toBe(
    "6000 notas, y se admiten 5000",
  );
  expect(describirPista({ ...pista, notas: 0, grave: null, agudo: null }, 5000)).toBe("solo percusión");
});

test("avisa si el archivo tiene varios tempos u otro compás", () => {
  const ritmo = { negras_por_minuto: 90, numerador: 3, denominador: 4, compas_1: 0, margen: 0.01 };
  const leido = { id: "", nombre: "", pistas: [], maximo: 5000, tempos: 1, compases: ["3/4"] };
  expect(describirRitmo(leido, ritmo)).toEqual([]);
  expect(describirRitmo({ ...leido, compases: [] }, ritmo)).toEqual([]);
  const [tempos, compases] = describirRitmo({ ...leido, tempos: 4, compases: ["3/4", "2/4"] }, ritmo);
  expect(tempos).toContain("4 tempos");
  expect(compases).toContain("está en 3/4 y 2/4 y tu canción, en 3/4");
});

test("dice cuántos compases van antes del 1", () => {
  const guardado = { ruta: "", notas: 3, fuera: 0, compases_previos: 0 };
  expect(describirExportado(guardado)).toEqual([]);
  expect(describirExportado({ ...guardado, compases_previos: 1 })[0]).toContain("un compás antes");
  expect(describirExportado({ ...guardado, compases_previos: 2 })[0]).toContain("empieza 2 compases antes");
});
