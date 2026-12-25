import { beforeEach, expect, test, vi } from "vitest";
import { ContextoSimulado } from "../audio/contexto.prueba";
import { Reproductor } from "../audio/reproductor";
import type { Proyecto } from "../puente/contratos";
import { bien, publicar, trabajo } from "../puente/puente.prueba";
import { usarEscucha } from "./escucha";
import { usarProyecto } from "./proyecto";

const escena = { titulo: "Mía", duracion: 60, tubos: [], golpes: [], pulsos: [], compases: [] };
const proyecto: Proyecto = {
  cancion: { nombre: "Mía", audio: "http://x/medios/1", duracion: 60, sha256: "ab" },
  onda: { direccion: "http://x/medios/onda", tramos_por_segundo: 200 },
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
const cancion = vi.spyOn(Reproductor.prototype, "oirCancion");

beforeEach(async () => {
  usarProyecto.setState(usarProyecto.getInitialState(), true);
  vi.stubGlobal("AudioContext", ContextoSimulado);
  vi.stubGlobal("fetch", async () => new Response(new ArrayBuffer(8)));
  publicar({
    importar_cancion: () => bien({ job_id: "1" }),
    consultar_trabajo: () => bien(trabajo({ estado: "completado", resultado: proyecto })),
    componer_escena: () => bien(escena),
  });
  await usarProyecto.getState().elegirCancion();
});

test("se oye la canción, las notas o las dos", () => {
  const sonora = { t: 2, duracion: 0.5, midi: 61 };
  expect(notas).toHaveBeenLastCalledWith([sonora]);
  usarEscucha.getState().elegir("cancion");
  expect(notas).toHaveBeenLastCalledWith([]);
  expect(cancion).toHaveBeenLastCalledWith(true);
  usarEscucha.getState().elegir("notas");
  expect(notas).toHaveBeenLastCalledWith([sonora]);
  expect(cancion).toHaveBeenLastCalledWith(false);
});

test("las notas siguen al tono y a cada cambio, y otra canción vuelve a oírse entera", async () => {
  usarProyecto.getState().ponerTono(-2);
  expect(notas).toHaveBeenLastCalledWith([{ t: 2, duracion: 0.5, midi: 59 }]);
  usarProyecto.getState().cambiarPartitura({ notas: [] });
  expect(notas).toHaveBeenLastCalledWith([]);
  usarEscucha.getState().elegir("notas");
  await usarProyecto.getState().elegirCancion();
  expect(usarEscucha.getState().oir).toBe("las_dos");
});
