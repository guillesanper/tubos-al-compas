import { afterEach, expect, test, vi } from "vitest";
import { ContextoSimulado } from "./contexto.prueba";
import { MARGEN, Reproductor } from "./reproductor";

const audio = () => ({}) as unknown as AudioBuffer;

function crear() {
  const contexto = new ContextoSimulado();
  contexto.currentTime = 100;
  const reproductor = new Reproductor(contexto as unknown as AudioContext, audio());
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
  contexto.currentTime = 101;
  reproductor.reproducir(20);
  expect(contexto.arranques).toHaveLength(2);
  expect(contexto.arranques[0]!.parada).toBeCloseTo(101.01);
  expect(contexto.arranques[1]!.parada).toBeNull();
});

test("al cambiar de versión se sigue en el mismo instante de la canción", () => {
  const { contexto, reproductor } = crear();
  reproductor.reproducir(10);
  const origen = 100 + MARGEN - 10;
  contexto.currentTime = 105;
  reproductor.ponerTransportada(audio());
  contexto.currentTime = 112.345;
  reproductor.escuchar("original");
  expect(contexto.arranques).toHaveLength(3);
  for (const { cuando, desplazamiento } of contexto.arranques) {
    expect(cuando - desplazamiento).toBeCloseTo(origen, 9);
  }
  // Cada una entra cuando la anterior empieza a apagarse: no hay hueco.
  expect(contexto.arranques[0]!.parada).toBeGreaterThan(contexto.arranques[1]!.cuando);
  expect(contexto.arranques[1]!.parada).toBeGreaterThan(contexto.arranques[2]!.cuando);
  expect(contexto.arranques[2]!.parada).toBeNull();
  contexto.currentTime = 120;
  expect(reproductor.posicion(0)).toBeCloseTo(120 - origen, 9);
});

test("al cambiar antes del segundo 0, la nueva también espera a su sitio", () => {
  const { contexto, reproductor } = crear();
  reproductor.ponerTransportada(audio());
  reproductor.reproducir(-2);
  contexto.currentTime = 101;
  reproductor.escuchar("original");
  const [anterior, nueva] = contexto.arranques;
  expect(anterior!.parada).toBeLessThan(anterior!.cuando);
  expect(nueva).toMatchObject({ desplazamiento: 0, parada: null });
  expect(nueva!.cuando).toBeCloseTo(100 + MARGEN + 2, 9);
});

test("cambiar recién pulsado «Reproducir» no empieza antes de tiempo", () => {
  const { contexto, reproductor } = crear();
  reproductor.ponerTransportada(audio());
  reproductor.reproducir(0);
  reproductor.escuchar("original");
  expect(contexto.arranques[1]).toMatchObject({ desplazamiento: 0 });
});

test("en silencio, cambiar de versión no hace sonar nada", () => {
  const { contexto, reproductor } = crear();
  reproductor.ponerTransportada(audio());
  reproductor.escuchar("original");
  expect(contexto.arranques).toHaveLength(0);
});

test("al 50 %, la canción avanza la mitad y el audio lento empieza en su sitio", () => {
  const { contexto, reproductor } = crear();
  reproductor.reproducir(8);
  contexto.currentTime = 102 + MARGEN;
  reproductor.ponerLento({ velocidad: 0.5, audio: audio() });
  // Sigue por el segundo 10, que en el audio lento es el 20.
  expect(contexto.arranques[1]!.desplazamiento).toBeCloseTo(20, 9);
  contexto.currentTime += MARGEN + 3;
  expect(reproductor.posicion(0)).toBeCloseTo(11.5, 9);
  reproductor.ponerLento(null);
  expect(contexto.arranques[2]!.desplazamiento).toBeCloseTo(11.5, 9);
});

test("repetir un trozo 50 veces no acumula desfase, ni al cambiar de versión a mitad", () => {
  vi.useFakeTimers();
  const { contexto, reproductor } = crear();
  const tramo = { inicio: 12.345, fin: 13.577 };
  reproductor.ponerNotas([{ t: 12.9, duracion: 0.2, midi: 60 }]);
  reproductor.ponerTransportada(audio());
  reproductor.ponerTramo(tramo);
  reproductor.reproducir(0);
  const origen = 100 + MARGEN;
  for (let i = 0; i < 130; i++) {
    contexto.currentTime += 0.5;
    vi.advanceTimersByTime(500);
    if (i === 40) reproductor.escuchar("original");
    const pasado = (contexto.currentTime - origen) % (tramo.fin - tramo.inicio);
    expect(reproductor.posicion(0)).toBeCloseTo(tramo.inicio + pasado, 7);
  }
  const suenan = contexto.arranques.filter(({ cuando, parada }) => (parada ?? Infinity) > cuando);
  const esNota = ({ desplazamiento }: { desplazamiento: number }) => desplazamiento === 0;
  const notas = suenan.filter(esNota);
  expect(notas.length).toBeGreaterThan(50);
  notas.forEach(({ cuando }, i) => expect(cuando).toBeCloseTo(origen + 0.555 + i * 1.232, 7));
  // Cada vuelta de la canción está en el mismo sitio respecto al reloj.
  for (const { cuando, desplazamiento } of suenan.filter((a) => !esNota(a))) {
    const vueltas = (cuando - origen - (desplazamiento - tramo.inicio)) / 1.232;
    expect(vueltas).toBeCloseTo(Math.round(vueltas), 6);
  }
  reproductor.callar();
  vi.useRealTimers();
});
