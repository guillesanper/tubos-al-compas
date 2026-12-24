import { expect, test } from "vitest";
import { contarFotogramas, instanteDelFotograma } from "./formato";

test("el vídeo empieza con la entrada y llega hasta el final de la escena", () => {
  expect(instanteDelFotograma(0, 60, 2)).toBe(-2);
  expect(contarFotogramas(8, 30, 2)).toBe(301);
  expect(instanteDelFotograma(300, 30, 2)).toBe(8);
});

test("ningún fotograma pasa del final", () => {
  expect(contarFotogramas(1.01, 60, 2)).toBe(181);
  expect(instanteDelFotograma(180, 60, 2)).toBeLessThanOrEqual(1.01);
  expect(instanteDelFotograma(181, 60, 2)).toBeGreaterThan(1.01);
});

test("el redondeo de los decimales no quita fotogramas", () => {
  // 0.1 + 0.2 no es 0.3, y 4.35 * 100 es algo menos que 435.
  for (let n = 1; n < 20_000; n++) {
    expect(contarFotogramas(n / 60 - 0.7, 60, 0.7)).toBe(n + 1);
  }
});

test("el instante no acumula error en un vídeo de 5 minutos", () => {
  expect(instanteDelFotograma(18_120, 60, 2)).toBe(300);
});
