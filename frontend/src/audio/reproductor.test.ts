import { afterEach, expect, test, vi } from "vitest";
import { ContextoSimulado } from "./contexto.prueba";
import { MARGEN, Reproductor } from "./reproductor";

function crear() {
  const contexto = new ContextoSimulado();
  contexto.currentTime = 100;
  const reproductor = new Reproductor(
    contexto as unknown as AudioContext,
    {} as unknown as AudioBuffer,
  );
  return { contexto, reproductor };
}

afterEach(() => vi.restoreAllMocks());

test.each([-2, 0, 12.5])("desde %d, el audio suena en el instante que se dibuja", (desde) => {
  const { contexto, reproductor } = crear();
  reproductor.reproducir(desde);
  const { cuando, desplazamiento } = contexto.arranques[0]!;
  for (const espera of [2.5, 3, 10]) {
    contexto.currentTime = 100 + espera;
    const oido = desplazamiento + contexto.currentTime - cuando;
    expect(reproductor.posicion(0)).toBeCloseTo(oido, 9);
  }
});

test("antes del segundo 0 hay silencio y la imagen ya avanza", () => {
  const { contexto, reproductor } = crear();
  reproductor.reproducir(-2);
  expect(contexto.arranques[0]!.cuando).toBeCloseTo(100 + MARGEN + 2);
  expect(contexto.arranques[0]!.desplazamiento).toBe(0);
  contexto.currentTime = 100 + MARGEN + 0.5;
  expect(reproductor.posicion(0)).toBeCloseTo(-1.5);
});

test("la latencia retrasa la imagen, sin retroceder al arrancar", () => {
  const { contexto, reproductor } = crear();
  contexto.outputLatency = 0.03;
  reproductor.reproducir(5);
  expect(reproductor.posicion(0.1)).toBe(5);
  contexto.currentTime = 100 + MARGEN + 1;
  expect(reproductor.posicion(0)).toBeCloseTo(6 - 0.03);
  expect(reproductor.posicion(0.1)).toBeCloseTo(6 - 0.03 - 0.1);
  expect(reproductor.posicion(-0.1)).toBeCloseTo(6 - 0.03 + 0.1);
});

test("usa la salida medida y nunca pasa del reloj del audio", () => {
  const { contexto, reproductor } = crear();
  reproductor.reproducir(0);
  contexto.currentTime = 102;
  vi.spyOn(contexto, "getOutputTimestamp").mockReturnValue({
    contextTime: 101.9,
    performanceTime: 5000,
  });
  const ahora = vi.spyOn(performance, "now").mockReturnValue(5020);
  expect(reproductor.posicion(0)).toBeCloseTo(101.92 - 100 - MARGEN);
  // Una medida vieja, como al volver de una suspensión del equipo.
  ahora.mockReturnValue(9000);
  expect(reproductor.posicion(0)).toBeCloseTo(102 - 100 - MARGEN);
});

test("volver a reproducir corta lo anterior", () => {
  const { contexto, reproductor } = crear();
  reproductor.reproducir(0);
  reproductor.reproducir(20);
  expect(contexto.arranques).toHaveLength(2);
  expect(contexto.arranques[0]!.parada).toBeCloseTo(100.01);
  expect(contexto.arranques[1]!.parada).toBeNull();
});
