import { expect, test } from "vitest";
import { acotarArriba, ALTO_FILA, ALTO_REGLA, dentroDe, enT, enX, mirar, type Plano } from "./geometria";

const plano: Plano = {
  ancho: 1056, alto: 400, vista: { desde: 2, ancho: 10 }, arriba: 76, semitonos: 0,
  duracion: 60,
  ritmo: { negras_por_minuto: 60, numerador: 4, denominador: 4, compas_1: 1, margen: 0.01 },
};
// Del segundo 3 al 5, en Sol: de x = 156 a x = 356.
const nota = { tick: 960, duracion: 960, midi: 67 };
const fila = ALTO_REGLA + (76 - 67) * ALTO_FILA + 5;

test("cada punto corresponde a un instante, ida y vuelta", () => {
  for (const x of [56, 300, 1056]) expect(enX(plano, enT(plano, x))).toBeCloseTo(x, 9);
  expect(enX(plano, 3)).toBe(156);
});

test("distingue el cuerpo de una nota, su final y lo vacío", () => {
  const donde = (x: number, y = fila) => mirar(plano, [nota], x, y);
  expect(donde(160)).toMatchObject({ zona: "nota", nota, borde: false, midi: 67 });
  expect(donde(353)).toMatchObject({ zona: "nota", borde: true });
  expect(donde(357)).toMatchObject({ zona: "vacio", midi: 67 });
  expect(donde(200, fila + ALTO_FILA)).toMatchObject({ zona: "vacio", midi: 66 });
  expect(donde(10)).toEqual({ zona: "teclado", midi: 67 });
  expect(donde(156, 5)).toEqual({ zona: "regla", t: 3 });
});

test("con la canción transportada, la nota se ve donde suena", () => {
  const subida = { ...plano, semitonos: 2 };
  expect(mirar(subida, [nota], 200, fila)).toMatchObject({ zona: "vacio" });
  expect(mirar(subida, [nota], 200, fila - 2 * ALTO_FILA)).toMatchObject({ nota, midi: 69 });
});

test("un rectángulo elige lo que toca, en cualquier dirección", () => {
  expect(dentroDe(plano, [nota], [400, fila + 30], [340, fila])).toEqual([nota]);
  expect(dentroDe(plano, [nota], [360, 0], [900, 400])).toEqual([]);
});

test("no se pasa del teclado de un piano", () => {
  expect(acotarArriba(200, 400)).toBe(108);
  expect(acotarArriba(0, 400)).toBe(40);
});
