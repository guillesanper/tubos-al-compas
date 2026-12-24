import { expect, test } from "vitest";
import { aYuv420, bytesPorFotograma } from "./yuv";

type Color = readonly [number, number, number];

const convertir = (colores: readonly Color[], ancho: number, alto: number) =>
  aYuv420(new Uint8ClampedArray(colores.flatMap((color) => [...color, 255])), ancho, alto);

/** bt709 con el rango completo, con decimales. */
const esperado = ([r, g, b]: Color) => {
  const y = 0.2126 * r + 0.7152 * g + 0.0722 * b;
  return [y, 128 + (b - y) / 1.8556, 128 + (r - y) / 1.5748].map((valor) => Math.min(255, valor));
};

test("convierte los colores lisos con un error de medio nivel", () => {
  const niveles = [0, 1, 64, 127, 200, 254, 255];
  for (const r of niveles)
    for (const g of niveles)
      for (const b of niveles) {
        const [y, , , , u, v] = convertir(Array(4).fill([r, g, b]), 2, 2);
        const correcto = esperado([r, g, b]);
        [y, u, v].forEach((valor, i) =>
          expect(Math.abs(valor! - correcto[i]!), `${r},${g},${b}`).toBeLessThan(0.52),
        );
      }
});

test("cada píxel tiene su luz y cada cuatro, la media de su color", () => {
  const cuatro: Color[] = [
    [255, 0, 0],
    [0, 255, 0],
    [0, 0, 255],
    [255, 255, 255],
  ];
  const [a, b, c, d, u, v] = convertir(cuatro, 2, 2);
  [a, b, c, d].forEach((y, i) => expect(y).toBeCloseTo(esperado(cuatro[i]!)[0]!, -0.31));
  const media = esperado([127.5, 127.5, 127.5]);
  expect([u, v]).toEqual([Math.round(media[1]!), Math.round(media[2]!)]);
});

test("los planos van seguidos y por filas", () => {
  const negro: Color = [0, 0, 0];
  const blanco: Color = [255, 255, 255];
  const azul: Color = [0, 0, 255];
  // 4 x 4: negro arriba a la izquierda, azul arriba a la derecha y blanco debajo.
  const fila = [negro, negro, azul, azul];
  const yuv = convertir([...fila, ...fila, ...Array(8).fill(blanco)], 4, 4);
  expect(yuv).toHaveLength(bytesPorFotograma(4, 4));
  const [y] = esperado(azul).map(Math.round);
  expect([...yuv.slice(0, 16)]).toEqual([0, 0, y, y, 0, 0, y, y, ...Array(8).fill(255)]);
  expect([...yuv.slice(16, 20)]).toEqual([128, 255, 128, 128]);
  expect([...yuv.slice(20)]).toEqual([128, Math.round(esperado(azul)[2]!), 128, 128]);
});
