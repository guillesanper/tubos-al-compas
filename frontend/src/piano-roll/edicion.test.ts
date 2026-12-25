import { expect, test } from "vitest";
import type { Nota } from "../puente/contratos";
import { alargar, anadir, borrar, type Limites, mover, pegar } from "./edicion";

const nota = (tick: number, midi: number, duracion = 480): Nota => ({ tick, midi, duracion });
const limites: Limites = { tick: [-240, 4000], midi: [21, 108] };
const [a, b, c] = [nota(0, 60), nota(480, 64), nota(960, 67)];
const notas = [a!, b!, c!];
const elegir = (...elegidas: Nota[]) => ({ notas, seleccion: new Set(elegidas) });

test("mueve solo la selección y la conserva elegida", () => {
  const cambio = mover(elegir(a!, b!), 240, -1, limites);
  expect(cambio.notas).toEqual([nota(240, 59), nota(720, 63), c]);
  expect([...cambio.seleccion]).toEqual([nota(240, 59), nota(720, 63)]);
  expect(cambio.notas).toContain(c);
  expect(notas).toEqual([nota(0, 60), nota(480, 64), nota(960, 67)]);
});

test("en los límites se para el grupo entero, sin deformarse", () => {
  expect(mover(elegir(a!, b!), -5000, 0, limites).notas.slice(0, 2)).toEqual([
    nota(-240, 60),
    nota(240, 64),
  ]);
  expect(mover(elegir(a!, c!), 0, 100, limites).notas.map(({ midi }) => midi)).toEqual([101, 64, 108]);
  // Una que ya estaba fuera puede volver, pero no alejarse.
  const fuera = nota(-900, 60);
  const conFuera = { notas: [fuera], seleccion: new Set([fuera]) };
  expect(mover(conFuera, -10, 0, limites).notas).toEqual([fuera]);
  expect(mover(conFuera, 900, 0, limites).notas).toEqual([a]);
});

test("al caer justo encima de otra la sustituye", () => {
  const cambio = mover(elegir(a!), 480, 4, limites);
  expect(cambio.notas).toEqual([nota(480, 64), c]);
  expect(anadir(notas, [nota(960, 67, 10)]).notas).toEqual([a, b, nota(960, 67, 10)]);
});

test("alarga y acorta sin que ninguna desaparezca", () => {
  expect(alargar(elegir(a!), 240, 240).notas[0]!.duracion).toBe(720);
  expect(alargar(elegir(a!), -9999, 240).notas[0]!.duracion).toBe(240);
  const corta = nota(0, 60, 100);
  const conCorta = { notas: [corta], seleccion: new Set([corta]) };
  expect(alargar(conCorta, -240, 240).notas[0]!.duracion).toBe(100);
});

test("pega en su sitio, con la misma forma, y deja fuera lo que no cabe", () => {
  const cambio = pegar(notas, [b!, c!], 3600, limites);
  expect(cambio.notas).toEqual([...notas, nota(3600, 64)]);
  expect(pegar(notas, [b!, c!], 1440, limites).notas).toEqual([
    ...notas,
    nota(1440, 64),
    nota(1920, 67),
  ]);
});

test("borra la selección", () => {
  expect(borrar(elegir(b!))).toEqual({ notas: [a, c], seleccion: new Set() });
});
