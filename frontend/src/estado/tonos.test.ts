import { expect, test } from "vitest";
import { mejorTono, probarTonos, tubosQueFaltan, tubosQueSeUsan } from "./tonos";
import { conOctava, conSostenidos, LOS_OCHO } from "./tubos";

const melodia = (...alturas: number[]) =>
  alturas.map((midi, i) => ({ tick: i * 480, duracion: 480, midi }));
const mejor = (alturas: number[], tubos = LOS_OCHO) => mejorTono(probarTonos(melodia(...alturas), tubos));

test("una melodía en Re mayor cabe entera bajando dos semitonos", () => {
  expect(mejor([62, 64, 66, 67, 69, 71, 73, 74])).toEqual({ semitonos: -2, caben: 8 });
});

test("a igualdad de notas gana el que menos cambia la canción", () => {
  // Ya cabe: se queda como está, aunque también quepa en otros.
  expect(mejor([60, 62])).toEqual({ semitonos: 0, caben: 2 });
  // Do♯ cabe subiendo o bajando uno: hacia arriba.
  expect(mejor([61])).toEqual({ semitonos: 1, caben: 1 });
});

test("si no caben todas, da el tono con más notas", () => {
  const cromatica = Array.from({ length: 13 }, (_, i) => 60 + i);
  const resultado = mejor(cromatica);
  expect(resultado).toEqual({ semitonos: 0, caben: 8 });
  expect(probarTonos(melodia(...cromatica), LOS_OCHO)).toHaveLength(25);
  expect(mejor(cromatica, cromatica).caben).toBe(13);
});

test("dice qué tubos faltan y cuáles se usan en el tono que se oye", () => {
  const notas = melodia(62, 66, 66, 20);
  expect(tubosQueFaltan(notas, LOS_OCHO, 0)).toEqual([66]);
  expect(tubosQueFaltan(notas, LOS_OCHO, 1)).toEqual([63]);
  expect(tubosQueSeUsan(notas, LOS_OCHO, 0)).toEqual([62]);
});

test("los grupos de tubos", () => {
  const ordenar = (tubos: readonly number[]) => tubos.toSorted((a, b) => a - b);
  expect(ordenar(conSostenidos(LOS_OCHO))).toEqual(Array.from({ length: 13 }, (_, i) => 60 + i));
  expect(conOctava(LOS_OCHO, "grave")).toHaveLength(15);
  const todos = conSostenidos(conOctava(conOctava(LOS_OCHO, "grave"), "aguda"));
  expect(ordenar(todos)).toEqual(Array.from({ length: 37 }, (_, i) => 48 + i));
});
