import { expect, test } from "vitest";
import { Recorrido } from "./recorrido";

test("sin repetir, a cualquier velocidad, ida y vuelta", () => {
  for (const velocidad of [1, 0.75, 0.5]) {
    const recorrido = new Recorrido(100, -2, velocidad);
    expect(recorrido.momento(-2)).toBe(100);
    expect(recorrido.momento(10)).toBeCloseTo(100 + 12 / velocidad, 9);
    expect(recorrido.instante(recorrido.momento(31.7))).toBeCloseTo(31.7, 9);
    expect(recorrido.momentos(1, 0, 1000)).toEqual([recorrido.momento(1)]);
  }
});

test("en 1000 vueltas no se acumula ningún error", () => {
  const tramo = { inicio: 12.345, fin: 12.345 + 4 * (60 / 97.3) };
  const recorrido = new Recorrido(5, 13, 0.75, tramo);
  const periodo = (tramo.fin - tramo.inicio) / 0.75;
  const momentos = recorrido.momentos(14, 5, 5 + 1000 * periodo);
  expect(momentos).toHaveLength(1000);
  momentos.forEach((momento, vuelta) => {
    expect(momento).toBeCloseTo(5 + 1 / 0.75 + vuelta * periodo, 7);
    expect(recorrido.instante(momento)).toBeCloseTo(14, 7);
  });
  // Lo que queda antes del punto de partida solo suena a partir de la segunda vuelta.
  expect(recorrido.momentos(12.5, 5, 5 + 3 * periodo)).toHaveLength(3);
  expect(recorrido.momentos(12.5, 5, 5 + periodo * 0.5)).toHaveLength(0);
  expect(recorrido.momentos(tramo.fin, 5, 100)).toEqual([]);
});

test("mirando a trozos no se pierde ni se repite nada", () => {
  const recorrido = new Recorrido(5, 1, 0.5, { inicio: 1, fin: 1.7 });
  const seguidos = [];
  for (let x = 5; x < 50; x += 0.37) seguidos.push(...recorrido.momentos(1, x, x + 0.37));
  expect(new Set(seguidos).size).toBe(seguidos.length);
  expect(seguidos.length).toBeGreaterThanOrEqual(33);
});
