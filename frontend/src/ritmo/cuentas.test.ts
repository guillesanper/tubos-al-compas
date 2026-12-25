import { expect, test } from "vitest";
import casos from "../../../pruebas/casos_de_ritmo.json";
import {
  alcance,
  aSegundos,
  aTicks,
  anadirPulsacion,
  leerTempo,
  negrasPorMinuto,
  pulsosPorMinuto,
  tempoDePulsaciones,
} from "./cuentas";

const pulsar = (tempo: number, cuantas: number, desvio = (_: number) => 0) =>
  Array.from({ length: cuantas }, (_, i) => 5000 + (i * 60_000) / tempo + desvio(i));

test("saca el tempo de las pulsaciones", () => {
  expect(tempoDePulsaciones(pulsar(97.3, 3))).toBeNull();
  expect(tempoDePulsaciones(pulsar(97.3, 4))).toBeCloseTo(97.3, 6);
  // Con 30 ms arriba y abajo en 16 pulsaciones, el error es menor del 1,5 % que se supone.
  const torpe = tempoDePulsaciones(pulsar(97.3, 16, (i) => (i % 3 ? 30 : -30)))!;
  expect(Math.abs(torpe / 97.3 - 1)).toBeLessThan(0.015);
  expect(tempoDePulsaciones(pulsar(600, 8))).toBeNull();
});

test("tras una pausa larga se empieza de nuevo", () => {
  expect(anadirPulsacion([], 1000)).toEqual([1000]);
  expect(anadirPulsacion([1000], 1600)).toEqual([1000, 1600]);
  expect(anadirPulsacion([1000, 1600], 9000)).toEqual([9000]);
});

test("en 6/8 el pulso es la negra con puntillo", () => {
  const tipo = { numerador: 6, denominador: 8 };
  expect(negrasPorMinuto(60, tipo)).toBe(90);
  const ritmo = { ...tipo, negras_por_minuto: 90, compas_1: 0, margen: 0.01 };
  expect(pulsosPorMinuto(ritmo)).toBe(60);
  // Compases de 2 segundos: un quinto de compás entre un 1 %.
  expect(alcance({ ...ritmo, compas_1: 3 })).toBeCloseTo(43, 9);
});

test("lee el tempo escrito", () => {
  expect(leerTempo("120")).toEqual({ pulsos: 120, margen: 0.5 / 120 });
  expect(leerTempo(" 97,3 ")).toMatchObject({ pulsos: 97.3 });
  expect(leerTempo("97.30")!.margen).toBeCloseTo(0.005 / 97.3, 9);
  for (const malo of ["", "rápido", "5", "19", "301", "-90", "1e2"]) {
    expect(leerTempo(malo)).toBeNull();
  }
});

/** Python hace la misma cuenta y se prueba con la misma tabla: pruebas/test_ritmo.py. */
test.each(casos)("el tick $tick cae en el segundo que dice la tabla", ({ ritmo, tick, segundos }) => {
  expect(aSegundos(ritmo, tick)).toBeCloseTo(segundos, 9);
  expect(aTicks(ritmo, segundos)).toBeCloseTo(tick, 5);
});
