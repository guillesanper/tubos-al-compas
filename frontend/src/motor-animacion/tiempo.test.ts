import { expect, test } from "vitest";
import {
  aparicion,
  bordeInferior,
  desaparicion,
  DURACION_DESTELLO,
  esVisible,
  intensidadDestello,
  progreso,
} from "./tiempo";

test("el bloque aparece arriba y toca la línea en el instante del golpe", () => {
  expect(aparicion(10, 2)).toBe(8);
  expect(bordeInferior(10, 8, 2, 600, 500)).toBe(100);
  expect(bordeInferior(10, 9, 2, 600, 500)).toBe(350);
  expect(bordeInferior(10, 10, 2, 600, 500)).toBe(600);
});

test("la velocidad se deriva de la anticipación", () => {
  const velocidad = (anticipacion: number) =>
    bordeInferior(10, 10, anticipacion, 600, 500) - bordeInferior(10, 9, anticipacion, 600, 500);
  expect(velocidad(2)).toBeCloseTo(250);
  expect(velocidad(4)).toBeCloseTo(125);
});

test("un golpe se ve desde que aparece hasta que se apaga el destello", () => {
  expect(desaparicion(10)).toBe(10 + DURACION_DESTELLO);
  expect(esVisible(10, 7.999, 2)).toBe(false);
  expect(esVisible(10, 8, 2)).toBe(true);
  expect(esVisible(10, 10, 2)).toBe(true);
  expect(esVisible(10, desaparicion(10), 2)).toBe(false);
});

test("el destello empieza en el golpe y se apaga", () => {
  expect(intensidadDestello(10, 9.999)).toBe(0);
  expect(intensidadDestello(10, 10)).toBe(1);
  expect(intensidadDestello(10, 10 + DURACION_DESTELLO / 2)).toBeCloseTo(0.5);
  expect(intensidadDestello(10, desaparicion(10))).toBe(0);
});

test("el progreso no se sale de la canción", () => {
  expect(progreso(-1, 20)).toBe(0);
  expect(progreso(5, 20)).toBe(0.25);
  expect(progreso(25, 20)).toBe(1);
  expect(progreso(0, 0)).toBe(0);
});
