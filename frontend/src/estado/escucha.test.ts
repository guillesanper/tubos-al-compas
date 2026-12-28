import { beforeEach, expect, test, vi } from "vitest";
import { ContextoSimulado } from "../audio/contexto.prueba";
import { Reproductor } from "../audio/reproductor";
import type { Proyecto } from "../puente/contratos";
import { bien, NUEVO, publicar, trabajo } from "../puente/puente.prueba";
import { usarEscucha } from "./escucha";
import { usarProyecto } from "./proyecto";

const escena = { titulo: "Mía", duracion: 60, tubos: [], golpes: [], pulsos: [], compases: [] };
const proyecto: Proyecto = {
  cancion: { nombre: "Mía", audio: "http://x/medios/1", duracion: 60, sha256: "ab" },
  onda: { direccion: "http://x/medios/onda", tramos_por_segundo: 200 },
  deteccion: null,
  partitura: {
    ritmo: { negras_por_minuto: 60, numerador: 4, denominador: 4, compas_1: 1, margen: 0.001 },
    // La última cae después del final.
    notas: [
      { tick: 480, duracion: 240, midi: 61 },
      { tick: 48_000, duracion: 240, midi: 60 },
    ],
  },
  escena,
};
const notas = vi.spyOn(Reproductor.prototype, "ponerNotas");
const cancion = vi.spyOn(Reproductor.prototype, "ponerVolumen");

beforeEach(async () => {
  usarProyecto.setState(usarProyecto.getInitialState(), true);
  vi.stubGlobal("AudioContext", ContextoSimulado);
  vi.stubGlobal("fetch", async () => new Response(new ArrayBuffer(8)));
  publicar({
    importar_cancion: () => bien({ job_id: "1" }),
    consultar_trabajo: () => bien(trabajo({ estado: "completado", resultado: proyecto })),
    componer_escena: () => bien(escena),
  });
  await usarProyecto.getState().crear(...NUEVO);
});

test("se oye la canción, las notas o las dos", () => {
  const sonora = { t: 2, duracion: 0.5, midi: 61 };
  expect(notas).toHaveBeenLastCalledWith([sonora]);
  usarEscucha.getState().elegir("cancion");
  expect(notas).toHaveBeenLastCalledWith([]);
  expect(cancion).toHaveBeenCalledWith("cancion", 1);
  cancion.mockClear();
  usarEscucha.getState().elegir("notas");
  expect(notas).toHaveBeenLastCalledWith([sonora]);
  expect(cancion).toHaveBeenCalledWith("cancion", 0);
  // El volumen elegido vuelve al oír otra vez la canción.
  usarEscucha.getState().ponerVolumen("cancion", 0.3);
  expect(cancion).toHaveBeenLastCalledWith("notas", 0.6);
  expect(cancion).not.toHaveBeenCalledWith("cancion", 0.3);
  usarEscucha.getState().elegir("las_dos");
  expect(cancion).toHaveBeenCalledWith("cancion", 0.3);
});

test("las notas siguen al tono y a cada cambio, y otra canción vuelve a oírse entera", async () => {
  usarProyecto.getState().ponerTono(-2);
  expect(notas).toHaveBeenLastCalledWith([{ t: 2, duracion: 0.5, midi: 59 }]);
  usarProyecto.getState().cambiarPartitura({ notas: [] });
  expect(notas).toHaveBeenLastCalledWith([]);
  usarEscucha.getState().elegir("notas");
  await usarProyecto.getState().crear(...NUEVO);
  expect(usarEscucha.getState().oir).toBe("las_dos");
});
