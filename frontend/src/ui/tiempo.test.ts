import { expect, test } from "vitest";
import { formatearTiempo } from "./tiempo";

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
