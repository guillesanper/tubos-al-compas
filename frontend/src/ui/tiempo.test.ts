import { expect, test } from "vitest";
import { formatearInstante, formatearTiempo } from "./tiempo";

test.each([
  [0, "0:00"],
  [38.4, "0:38"],
  [65, "1:05"],
  [19.99998, "0:20"],
  [-0.1, "−0:01"],
  [-2, "−0:02"],
])("%d segundos se escriben %s", (t, texto) => {
  expect(formatearTiempo(t)).toBe(texto);
});

test("un instante con milésimas", () => {
  expect([0, 1.2345, 59.9996, 65.25].map(formatearInstante)).toEqual([
    "0:00,000",
    "0:01,235",
    "1:00,000",
    "1:05,250",
  ]);
});
