import { expect, test } from "vitest";
import { ajustarToma } from "./toma";

const limites = { tick: [-480, 9599], midi: [21, 108] } as const;
const nota = (tick: number, duracion = 480, midi = 60) => ({ tick, duracion, midi });

test("cada nota va a su línea más cercana, y dura al menos una casilla", () => {
  expect(ajustarToma([nota(-31.4, 90), nota(1441.2, 700)], 480, limites, null)).toEqual([
    nota(0, 480),
    nota(1440, 480),
  ]);
  expect(ajustarToma([nota(100.4, 239.7)], 1, limites, null)).toEqual([nota(100, 240)]);
});

test("en un trozo, lo que se adelanta a la vuelta siguiente va a su principio", () => {
  const trozo = { inicio: 1920, fin: 3840 };
  const toma = [nota(1880), nota(3790), nota(3300, 5000)];
  expect(ajustarToma(toma, 480, limites, trozo)).toEqual([
    nota(1920, 480),
    nota(1920, 480),
    nota(3360, 480),
  ]);
});

test("no sale del audio, y al repetir una nota la anterior se acorta", () => {
  expect(ajustarToma([nota(-700), nota(9590)], 480, limites, null)).toEqual([nota(-480)]);
  expect(ajustarToma([nota(0, 1000), nota(480), nota(480, 1000, 62)], 480, limites, null)).toEqual([
    nota(0, 480),
    nota(480, 480),
    nota(480, 960, 62),
  ]);
});
