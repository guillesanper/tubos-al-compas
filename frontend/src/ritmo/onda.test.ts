import { expect, test } from "vitest";
import { ampliar, crearOnda, encajar, extremosPorColumna, seguir } from "./onda";

test("al alejar no se pierde ningún golpe, y al acercar cada uno sigue en su sitio", () => {
  const extremos = new Int8Array(2 * 200 * 60);
  extremos[2 * 4321] = -90;
  extremos[2 * 4321 + 1] = 100;
  const onda = crearOnda(extremos, 200);
  expect(onda.pico).toBe(100);
  for (const vista of [{ desde: 0, ancho: 60 }, { desde: 20, ancho: 2 }, { desde: 21.3, ancho: 7.7 }]) {
    const columnas = extremosPorColumna(onda, vista, 1000);
    const x = Math.floor(((4321.5 / 200 - vista.desde) / vista.ancho) * 1000);
    expect([columnas[2 * x], columnas[2 * x + 1]]).toEqual([-90, 100]);
  }
});

test("la vista no se sale de la canción", () => {
  expect(encajar({ desde: -3, ancho: 10 }, 60)).toEqual({ desde: 0, ancho: 10 });
  expect(encajar({ desde: 55, ancho: 10 }, 60)).toEqual({ desde: 50, ancho: 10 });
  expect(encajar({ desde: 5, ancho: 0.1 }, 60)).toEqual({ desde: 5, ancho: 2 });
  expect(encajar({ desde: 5, ancho: 90 }, 1.5)).toEqual({ desde: 0, ancho: 1.5 });
});

test("al ampliar, el cursor no se mueve de la pantalla", () => {
  expect(ampliar({ desde: 10, ancho: 20 }, 2, 15, 60)).toEqual({ desde: 12.5, ancho: 10 });
  // Si no se veía, queda en el centro.
  expect(ampliar({ desde: 0, ancho: 8 }, 2, 40, 60)).toEqual({ desde: 38, ancho: 4 });
});

test("pasa la página cuando el cursor sale", () => {
  const vista = { desde: 10, ancho: 10 };
  expect(seguir(vista, 19, 60)).toBe(vista);
  expect(seguir(vista, 20.1, 60).desde).toBeCloseTo(19.1);
  expect(seguir(vista, 3, 60).desde).toBeCloseTo(2);
});
