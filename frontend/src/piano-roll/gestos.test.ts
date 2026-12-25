import { expect, test } from "vitest";
import type { Nota } from "../puente/contratos";
import { ALTO_FILA, ALTO_REGLA, type Plano, type Punto } from "./geometria";
import { continuar, empezar } from "./gestos";

// 100 píxeles por segundo y un segundo por negra, con el compás 1 al principio.
const plano: Plano = {
  ancho: 1056, alto: 400, vista: { desde: 0, ancho: 10 }, arriba: 76, semitonos: 0, duracion: 60,
  ritmo: { negras_por_minuto: 60, numerador: 4, denominador: 4, compas_1: 0, margen: 0.01 },
};
const en = (segundos: number, midi: number): Punto => [
  56 + segundos * 100,
  ALTO_REGLA + (76 - midi) * ALTO_FILA + 8,
];
const nota = (tick: number, midi: number, duracion = 480): Nota => ({ tick, midi, duracion });
const [a, b] = [nota(480, 60), nota(960, 64)];
const notas = [a!, b!];
const sinElegir = { notas, seleccion: new Set<Nota>() };

function arrastrar(desde: Punto, hasta: Punto, { varias = false, inicial = sinElegir, en = plano } = {}) {
  const gesto = empezar(en, inicial, 480, desde, varias)!;
  return continuar(gesto, en, hasta).alSoltar;
}

test("un clic en un hueco pone una nota en su casilla, y arrastrando se alarga", () => {
  expect(arrastrar(en(4.7, 67), en(4.7, 67)).notas).toEqual([a, b, nota(1920, 67)]);
  expect(arrastrar(en(4.7, 67), en(6.2, 67)).notas).toEqual([a, b, nota(1920, 67, 1440)]);
  // Justo en una línea, en la casilla que empieza ahí.
  expect(arrastrar(en(5, 67), en(5, 67)).notas.at(-1)).toEqual(nota(2400, 67));
});

test("con la canción transportada se escribe lo que se oye", () => {
  const cambio = arrastrar(en(4.7, 67), en(4.7, 67), { en: { ...plano, semitonos: 2 } });
  expect(cambio.notas.at(-1)!.midi).toBe(65);
});

test("arrastrar una nota la mueve a la rejilla, y su final la alarga", () => {
  expect(arrastrar(en(1.4, 60), en(3.3, 62)).notas).toEqual([b, nota(1440, 62)]);
  expect(arrastrar(en(1.97, 60), en(4.1, 60)).notas).toEqual([nota(480, 60, 1440), b]);
  // Un temblor de la mano no cambia nada.
  const [x, y] = en(1.4, 60);
  expect(arrastrar([x, y], [x + 3, y + 1]).notas).toBe(notas);
  // Mover solo la altura no cambia el tiempo de una nota que no está en la rejilla.
  const suelta = nota(500, 60);
  const inicial = { notas: [suelta], seleccion: new Set<Nota>() };
  expect(arrastrar(en(1.4, 60), en(1.45, 65), { inicial }).notas).toEqual([nota(500, 65)]);
});

test("de varias elegidas, arrastrar las mueve todas y un clic se queda con una", () => {
  const inicial = { notas, seleccion: new Set(notas) };
  expect(arrastrar(en(1.4, 60), en(2.4, 60), { inicial }).notas).toEqual([
    nota(960, 60),
    nota(1440, 64),
  ]);
  expect([...arrastrar(en(1.4, 60), en(1.4, 60), { inicial }).seleccion]).toEqual([a]);
});

test("con Mayúsculas se eligen varias sin escribir nada", () => {
  const todas = arrastrar(en(0.5, 68), en(3.5, 58), { varias: true });
  expect(todas.notas).toBe(notas);
  expect([...todas.seleccion]).toEqual(notas);
  const inicial = { notas, seleccion: new Set(notas) };
  expect([...arrastrar(en(1.4, 60), en(1.4, 60), { varias: true, inicial }).seleccion]).toEqual([b]);
});

test("en la regla, un clic no repite nada y arrastrar repite los pulsos enteros que toca", () => {
  const trozo = (desde: number, hasta: number) => {
    const gesto = empezar(plano, sinElegir, 120, [en(desde, 0)[0], 10], false)!;
    const final = continuar(gesto, plano, [en(hasta, 0)[0], 10]);
    expect(final.alSoltar.notas).toBe(notas);
    return final.tipo === "repetir" ? final.trozo : undefined;
  };
  expect(trozo(1.3, 1.3)).toBeNull();
  expect(trozo(1.3, 3.2)).toEqual({ inicio: 480, fin: 1920 });
  expect(trozo(3.2, 1.3)).toEqual({ inicio: 480, fin: 1920 });
  expect(trozo(1.3, -4)).toEqual({ inicio: 0, fin: 960 });
});

test("en el teclado se toca la tecla que hay debajo, también arrastrando", () => {
  const gesto = empezar(plano, sinElegir, 480, [20, en(0, 67)[1]], false)!;
  expect(gesto).toMatchObject({ tipo: "tocar", midi: 67 });
  expect(continuar(gesto, plano, [20, en(0, 65)[1]])).toMatchObject({ midi: 65 });
});
