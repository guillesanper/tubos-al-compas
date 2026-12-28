import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { ContextoSimulado } from "../audio/contexto.prueba";
import { MARGEN } from "../audio/reproductor";
import type { Proyecto } from "../puente/contratos";
import { bien, NUEVO, publicar, trabajo } from "../puente/puente.prueba";
import { usarArchivo } from "./archivo";
import { usarEnsayo } from "./ensayo";
import { usarGrabacion } from "./grabacion";
import { leerNotas, usarNotas } from "./notas";
import { usarProyecto } from "./proyecto";
import { usarReproduccion } from "./reproduccion";
import { ENTRE_CLICS, usarRetraso } from "./retraso";

const escena = { titulo: "Mía", duracion: 60, tubos: [], golpes: [], pulsos: [], compases: [] };
// Medio segundo por negra: un tick es 1/960 s. El compás 1 empieza en el segundo 1.
const ritmo = {
  negras_por_minuto: 120, numerador: 4, denominador: 4, compas_1: 1, margen: 0.001,
};
const proyecto: Proyecto = {
  cancion: { nombre: "Mía", audio: "http://x/medios/1", duracion: 60, sha256: "ab" },
  onda: { direccion: "http://x/medios/onda", tramos_por_segundo: 200 },
  partitura: { ritmo, notas: [] },
  deteccion: null,
  escena,
};
const COMPAS = 2;
const grabacion = () => usarGrabacion.getState();
const ticks = () => leerNotas().map(({ tick }) => tick);

/** Toca una tecla en ese momento del reloj del audio. */
function tocar(codigo: string, momento: number, duracion = 0.2) {
  irA(momento);
  grabacion().pulsar(codigo, momento * 1000);
  irA(momento + duracion);
  grabacion().soltar(codigo, (momento + duracion) * 1000);
}
const irA = (momento: number) => {
  ContextoSimulado.ultimo.currentTime = Math.max(ContextoSimulado.ultimo.currentTime, momento);
};

beforeEach(async () => {
  for (const estado of [usarNotas, usarGrabacion, usarEnsayo, usarReproduccion, usarRetraso]) {
    (estado as typeof usarNotas).setState((estado as typeof usarNotas).getInitialState(), true);
  }
  usarProyecto.setState(usarProyecto.getInitialState(), true);
  vi.stubGlobal("AudioContext", ContextoSimulado);
  // El reloj de los eventos y el del audio van a la vez: así cada pulsación es exacta.
  vi.spyOn(ContextoSimulado.prototype, "getOutputTimestamp").mockImplementation(function (
    this: ContextoSimulado,
  ) {
    return { contextTime: this.currentTime, performanceTime: this.currentTime * 1000 + 1e-9 };
  });
  vi.spyOn(performance, "now").mockImplementation(() => ContextoSimulado.ultimo.currentTime * 1000);
  vi.stubGlobal("fetch", async () => new Response(new ArrayBuffer(8)));
  publicar({
    importar_cancion: () => bien({ job_id: "1" }),
    consultar_trabajo: () => bien(trabajo({ estado: "completado", resultado: proyecto })),
    componer_escena: () => bien(escena),
    anunciar_cambios: () => bien({ hecho: true }),
  });
  await usarProyecto.getState().crear(...NUEVO);
  usarNotas.getState().ponerRejilla(1);
});
afterEach(() => vi.restoreAllMocks());

test("cuenta un compás y cada pulsación cae en su tick", () => {
  grabacion().grabar();
  const inicio = MARGEN + COMPAS;
  const { reproductor } = usarProyecto.getState();
  expect(reproductor!.falta).toBeCloseTo(inicio);
  // Los cuatro clics, y la canción por el compás 1.
  const arranques = ContextoSimulado.ultimo.arranques.map(({ cuando }) => cuando);
  for (const i of [0, 1, 2, 3]) expect(arranques).toContainEqual(expect.closeTo(MARGEN + i / 2));
  expect(ContextoSimulado.ultimo.arranques).toContainEqual({
    cuando: expect.closeTo(inicio), desplazamiento: 1, parada: null,
  });

  tocar("KeyD", inicio - 1);
  tocar("KeyA", inicio);
  tocar("KeyS", inicio + 100 / 960);
  tocar("KeyK", inicio + 1801 / 960, 480 / 960);
  expect(leerNotas()).toEqual([]);
  grabacion().terminar();
  expect(leerNotas()).toEqual([
    { tick: 0, duracion: 192, midi: 60 },
    { tick: 100, duracion: 192, midi: 62 },
    { tick: 1801, duracion: 480, midi: 72 },
  ]);
  expect(usarNotas.getState().seleccion.size).toBe(3);
  expect(usarReproduccion.getState().marcha).toBe("en_pausa");
  usarNotas.getState().deshacer();
  expect(leerNotas()).toEqual([]);
});

test("a velocidad lenta caen en el mismo tick", () => {
  const { reproductor } = usarProyecto.getState();
  reproductor!.ponerLento({ velocidad: 0.5, audio: {} as AudioBuffer });
  grabacion().grabar();
  const inicio = MARGEN + 2 * COMPAS;
  expect(reproductor!.falta).toBeCloseTo(inicio);
  for (const tick of [0, 333, 960, 4801]) tocar("KeyG", inicio + tick / 480, 0.25);
  grabacion().terminar();
  expect(ticks()).toEqual([0, 333, 960, 4801]);
  expect(leerNotas()[0]!.duracion).toBe(120);
});

test("en cada vuelta de una repetición, también al soltar en la siguiente", () => {
  usarEnsayo.getState().ponerTrozo({ inicio: 1920, fin: 3840 });
  grabacion().grabar();
  const inicio = MARGEN + COMPAS;
  tocar("KeyA", inicio + 0.5);
  tocar("KeyS", inicio + 1 * COMPAS + 0.75);
  tocar("KeyD", inicio + 37 * COMPAS + 1);
  tocar("KeyF", inicio + 38 * COMPAS - 0.1, 0.5);
  // La misma nota en el mismo sitio de otra vuelta no se repite.
  tocar("KeyA", inicio + 40 * COMPAS + 0.5);
  grabacion().terminar();
  expect(leerNotas().map(({ tick, midi }) => [tick, midi])).toEqual([
    [2400, 60], [2640, 62], [2880, 64], [3744, 65],
  ]);
  expect(leerNotas().at(-1)!.duracion).toBe(96);
  expect(usarNotas.getState().pasado).toHaveLength(1);
});

test("lo que se toca en una vuelta se oye en la siguiente", () => {
  usarEnsayo.getState().ponerTrozo({ inicio: 1920, fin: 3840 });
  grabacion().grabar();
  const inicio = MARGEN + COMPAS;
  tocar("KeyA", inicio + 0.5, 0);
  const siguiente = ContextoSimulado.ultimo.arranques.filter(
    ({ cuando }) => Math.abs(cuando - (inicio + COMPAS + 0.5)) < 1e-6,
  );
  expect(siguiente.length).toBeGreaterThan(0);
});

test("empieza en el compás del cursor, se ajusta a la rejilla y descuenta el retraso", () => {
  usarNotas.getState().ponerRejilla(240);
  usarReproduccion.getState().buscar(1 + 2 * COMPAS + 0.7);
  usarReproduccion.getState().ajustar({ latencia: 0.1 });
  grabacion().ponerRetraso(0.05);
  grabacion().grabar();
  const inicio = MARGEN + COMPAS;
  tocar("KeyA", inicio + 0.15 + 0.03);
  tocar("KeyS", inicio + 0.15 + 0.27);
  // Se llega al final con una tecla apretada.
  irA(inicio + 1);
  grabacion().pulsar("KeyD", (inicio + 0.65) * 1000);
  usarReproduccion.getState().pausar();
  expect(ticks()).toEqual([3840, 4080, 4320]);
  expect(grabacion()).toMatchObject({ grabando: false, toma: [], tocadas: new Set() });
});

test("transportada, se escribe lo que hay que escribir para que suene esa nota", () => {
  usarProyecto.getState().ponerTono(2);
  grabacion().cambiarOctava(-1);
  grabacion().grabar();
  tocar("KeyA", MARGEN + COMPAS);
  grabacion().terminar();
  expect(leerNotas()[0]!.midi).toBe(46);
});

test("sin terminar cuenta como cambio sin guardar, y al abrir otra canción no pasa a ella", async () => {
  grabacion().grabar();
  tocar("KeyA", MARGEN + COMPAS);
  await vi.waitFor(() => expect(usarArchivo.getState().sinGuardar).toBe(true));
  await usarProyecto.getState().crear(...NUEVO);
  expect(grabacion()).toMatchObject({ grabando: false, toma: [] });
  expect(leerNotas()).toEqual([]);
  await vi.waitFor(() => expect(usarArchivo.getState().sinGuardar).toBe(false));
});

test("mide el retraso con la mediana y no se fía de unas pulsaciones desiguales", () => {
  vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
  const probar = (retrasos: number[]) => {
    usarRetraso.getState().medir();
    const inicio = ContextoSimulado.ultimo.currentTime + MARGEN;
    retrasos.forEach((retraso, i) => {
      const momento = inicio + i * ENTRE_CLICS + retraso;
      irA(momento);
      usarRetraso.getState().pulsar(momento * 1000);
    });
    vi.advanceTimersByTime(20_000);
    return usarRetraso.getState();
  };
  usarReproduccion.getState().ajustar({ latencia: 0.02 });
  // Las cuatro primeras no cuentan, y una mala no cambia el resultado.
  const buenas = Array.from({ length: 16 }, (_, i) => (i < 4 ? 0.3 : 0.12 + (i % 3) * 0.01));
  buenas[9] = 0.4;
  expect(probar(buenas)).toMatchObject({ midiendo: false, resultado: "medido" });
  expect(grabacion().retraso).toBeCloseTo(0.11, 2);
  const malas = Array.from({ length: 16 }, (_, i) => (i % 4) * 0.15 - 0.1);
  expect(probar(malas).resultado).toBe("irregular");
  expect(probar([0, 0, 0, 0, 0.1]).resultado).toBe("pocas");
  expect(grabacion().retraso).toBeCloseTo(0.11, 2);
  vi.useRealTimers();
});
