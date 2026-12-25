import { expect, test } from "vitest";
import { Comparador } from "./comparador";
import { ContextoSimulado } from "./contexto.prueba";
import { MARGEN } from "./reproductor";

const DURACION = 60;
const audio = () => ({ duration: DURACION }) as unknown as AudioBuffer;

function crear() {
  const contexto = new ContextoSimulado();
  contexto.currentTime = 100;
  const comparador = new Comparador(contexto as unknown as AudioContext, audio());
  return { contexto, comparador };
}

test("al cambiar de versión se sigue en el mismo instante de la canción", () => {
  const { contexto, comparador } = crear();
  comparador.reproducir(10);
  const origen = 100 + MARGEN - 10;
  contexto.currentTime = 105;
  comparador.ponerTransportada(audio());
  contexto.currentTime = 112.345;
  comparador.escuchar("original");
  expect(contexto.arranques).toHaveLength(3);
  for (const { cuando, desplazamiento } of contexto.arranques) {
    expect(cuando - desplazamiento).toBeCloseTo(origen, 9);
  }
  // Cada una entra cuando la anterior empieza a apagarse: no hay hueco.
  expect(contexto.arranques[0]!.parada).toBeGreaterThan(contexto.arranques[1]!.cuando);
  expect(contexto.arranques[1]!.parada).toBeGreaterThan(contexto.arranques[2]!.cuando);
  expect(contexto.arranques[2]!.parada).toBeNull();
  contexto.currentTime = 120;
  expect(comparador.posicion()).toBeCloseTo(120 - origen, 9);
});

test("cambiar recién pulsado «Reproducir» no empieza antes de tiempo", () => {
  const { contexto, comparador } = crear();
  comparador.ponerTransportada(audio());
  comparador.reproducir(0);
  comparador.escuchar("original");
  expect(contexto.arranques[1]).toMatchObject({ desplazamiento: 0 });
});

test("en silencio, cambiar de versión no hace sonar nada", () => {
  const { contexto, comparador } = crear();
  comparador.ponerTransportada(audio());
  comparador.escuchar("original");
  expect(contexto.arranques).toHaveLength(0);
});

test("la posición no pasa del final", () => {
  const { contexto, comparador } = crear();
  comparador.reproducir(59);
  contexto.currentTime = 200;
  expect(comparador.posicion()).toBe(DURACION);
});
