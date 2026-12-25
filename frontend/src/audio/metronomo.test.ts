import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { ContextoSimulado } from "./contexto.prueba";
import { Metronomo } from "./metronomo";
import { MARGEN, Reproductor } from "./reproductor";

const pulsos = (cada: number, cuantos = 400) =>
  Array.from({ length: cuantos }, (_, i) => ({ t: i * cada, numero: (i % 4) + 1 }));

beforeEach(() => void vi.useFakeTimers());
afterEach(() => void vi.useRealTimers());

function crear() {
  const contexto = new ContextoSimulado();
  contexto.currentTime = 100;
  const avanzar = (segundos: number) => {
    for (let i = 0; i < segundos * 2; i++) {
      contexto.currentTime += 0.5;
      vi.advanceTimersByTime(500);
    }
  };
  return { contexto, avanzar };
}

test("cada pulso suena una vez y en su sitio, sin programarlos todos de golpe", () => {
  const { contexto, avanzar } = crear();
  const metronomo = new Metronomo(contexto as unknown as AudioContext);
  metronomo.poner(pulsos(0.61));
  metronomo.empezar(98, 2);
  expect(contexto.arranques.length).toBeLessThan(6);
  avanzar(60);
  const esperados = pulsos(0.61).filter(({ t }) => t >= 2 && t < 64.5);
  expect(contexto.arranques.map(({ cuando }) => cuando)).toEqual(esperados.map(({ t }) => 98 + t));
});

test("al cambiar los pulsos en marcha se quitan los que aún no han sonado", () => {
  const { contexto, avanzar } = crear();
  const metronomo = new Metronomo(contexto as unknown as AudioContext);
  metronomo.poner(pulsos(0.5));
  metronomo.empezar(100, 0);
  avanzar(3);
  metronomo.poner(pulsos(0.7));
  const vivos = contexto.arranques.filter(({ parada }) => parada === null);
  expect(vivos.map(({ cuando }) => +(cuando - 100).toFixed(3))).toEqual([3.5, 4.2, 4.9]);
  metronomo.callar();
  expect(contexto.arranques.every(({ parada }) => parada !== null)).toBe(true);
  avanzar(5);
  expect(contexto.arranques.filter(({ parada }) => parada === null)).toHaveLength(0);
});

test("sigue a la canción al buscar y al cambiar de versión", () => {
  const { contexto } = crear();
  const audio = {} as AudioBuffer;
  const reproductor = new Reproductor(contexto as unknown as AudioContext, audio);
  reproductor.ponerPulsos(pulsos(1));
  reproductor.reproducir(10.5);
  const origen = 100 + MARGEN - 10.5;
  const [cancion, ...clics] = contexto.arranques;
  expect(cancion!.desplazamiento).toBeCloseTo(10.5, 9);
  expect(clics.map(({ cuando }) => cuando)).toEqual([origen + 11, origen + 12]);
  reproductor.ponerTransportada(audio);
  expect(clics.every(({ parada }) => parada === null)).toBe(true);
  reproductor.callar();
  expect(clics.every(({ parada }) => parada !== null)).toBe(true);
});
