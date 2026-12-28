import { beforeEach, expect, test, vi } from "vitest";
import { ContextoSimulado } from "../audio/contexto.prueba";
import { Reproductor } from "../audio/reproductor";
import type { ApiPuente, Proyecto } from "../puente/contratos";
import { bien, NUEVO, publicar, trabajo } from "../puente/puente.prueba";
import { usarEnsayo } from "./ensayo";
import { usarNotas } from "./notas";
import { usarProyecto } from "./proyecto";
import { usarTransporte } from "./transporte";

const escena = { titulo: "Mía", duracion: 60, tubos: [], golpes: [], pulsos: [], compases: [] };
// Un segundo por negra, y compases de 4 segundos que empiezan en el 1.
const ritmo = {
  negras_por_minuto: 60, numerador: 4, denominador: 4, compas_1: 1, margen: 0.001,
};
const proyecto: Proyecto = {
  cancion: { nombre: "Mía", audio: "http://x/medios/1", duracion: 60, sha256: "ab" },
  onda: { direccion: "http://x/medios/onda", tramos_por_segundo: 200 },
  partitura: { ritmo, notas: [] },
  deteccion: null,
  escena,
};
const resultado = { audio: "http://x/medios/2", duracion: 60, semitonos: 2, variante: "r2" as const };
const lento = vi.spyOn(Reproductor.prototype, "ponerLento");
const tramo = vi.spyOn(Reproductor.prototype, "ponerTramo");
const estado = () => usarEnsayo.getState();

function preparar(api: Partial<ApiPuente> = {}) {
  publicar({
    importar_cancion: () => bien({ job_id: "importar" }),
    ralentizar_cancion: vi.fn(() => bien({ job_id: "lento" })),
    transportar_cancion: () => bien({ job_id: "transporte" }),
    cancelar_trabajo: vi.fn((job_id) => bien(trabajo({ job_id, estado: "cancelado" }))),
    componer_escena: () => bien(escena),
    consultar_trabajo: (id) => {
      const datos = { importar: proyecto, transporte: resultado, lento: { audio: "http://x/3" } }[id];
      return bien(trabajo({ estado: "completado", resultado: datos }));
    },
    ...api,
  });
}

beforeEach(async () => {
  usarProyecto.setState(usarProyecto.getInitialState(), true);
  usarTransporte.setState(usarTransporte.getInitialState(), true);
  vi.stubGlobal("AudioContext", ContextoSimulado);
  vi.stubGlobal("fetch", async () => new Response(new ArrayBuffer(8)));
  preparar();
  await usarProyecto.getState().crear(...NUEVO);
  lento.mockClear();
  tramo.mockClear();
});

test("pide la versión lenta de lo que se oye, y al volver al 100 % no pide nada", async () => {
  const { ralentizar_cancion } = window.pywebview!.api!;
  estado().elegirVelocidad(50);
  expect(estado()).toMatchObject({ velocidad: 50, preparando: true });
  await vi.waitFor(() => expect(estado().preparando).toBe(false));
  expect(ralentizar_cancion).toHaveBeenLastCalledWith("http://x/medios/1", 0, "r3", 50);
  expect(lento).toHaveBeenLastCalledWith({ velocidad: 0.5, audio: {} });
  // Al transportar hay que preparar la de la nueva versión, y nunca con la calidad rápida.
  usarTransporte.getState().ajustar({ semitonos: 2 });
  await usarTransporte.getState().transportar();
  await vi.waitFor(() => expect(estado().preparando).toBe(false));
  expect(ralentizar_cancion).toHaveBeenLastCalledWith("http://x/medios/1", 2, "r3", 50);
  estado().elegirVelocidad(100);
  expect(lento).toHaveBeenLastCalledWith(null);
  expect(ralentizar_cancion).toHaveBeenCalledTimes(2);
});

test("una versión lenta que llega tarde no se pone", async () => {
  let soltar = () => {};
  const espera = new Promise<void>((seguir) => (soltar = seguir));
  preparar({
    consultar_trabajo: async (job_id) => {
      await espera;
      return bien(trabajo({ job_id, estado: "completado", resultado: { audio: "http://x/3" } }));
    },
  });
  estado().elegirVelocidad(75);
  await new Promise((seguir) => setTimeout(seguir, 5));
  estado().elegirVelocidad(100);
  soltar();
  await vi.waitFor(() =>
    expect(window.pywebview!.api!.cancelar_trabajo).toHaveBeenCalledWith("lento"),
  );
  expect(lento.mock.calls.every(([puesto]) => puesto === null)).toBe(true);
  expect(estado()).toMatchObject({ velocidad: 100, preparando: false });
});

test("si falla, sigue a su velocidad y lo explica", async () => {
  const error = { codigo: "x", mensaje: "No.", solucion: "Repite." };
  preparar({ consultar_trabajo: () => bien(trabajo({ estado: "error", error })) });
  estado().elegirVelocidad(75);
  await vi.waitFor(() => expect(estado()).toMatchObject({ velocidad: 100, error, preparando: false }));
});

test("repite el compás del recuadro o las notas elegidas, y sigue al ritmo si se corrige", () => {
  usarNotas.getState().ponerCelda({ tick: 2400, midi: 60 });
  estado().alternarTrozo();
  expect(tramo).toHaveBeenLastCalledWith({ inicio: 5, fin: 9 });
  usarNotas.getState().ponerCelda({ tick: 6000, midi: 60 });
  estado().extenderTrozo();
  expect(tramo).toHaveBeenLastCalledWith({ inicio: 5, fin: 17 });
  usarProyecto.getState().cambiarPartitura({ ritmo: { ...ritmo, compas_1: 2 } });
  expect(tramo).toHaveBeenLastCalledWith({ inicio: 6, fin: 18 });
  estado().alternarTrozo();
  expect(tramo).toHaveBeenLastCalledWith(null);
  usarNotas.getState().elegir([{ tick: 1900, duracion: 480, midi: 60 }]);
  estado().alternarTrozo();
  expect(estado().trozo).toEqual({ inicio: 0, fin: 3840 });
});

test("otra canción empieza sin repetir y a su velocidad", async () => {
  estado().alternarTrozo();
  estado().elegirVelocidad(50);
  await usarProyecto.getState().crear(...NUEVO);
  expect(estado()).toMatchObject({ trozo: null, velocidad: 100, preparando: false });
});
