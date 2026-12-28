import { beforeEach, expect, test, vi } from "vitest";
import { ContextoSimulado } from "../audio/contexto.prueba";
import type { ApiPuente, Proyecto, Ritmo } from "../puente/contratos";
import { bien, publicar, trabajo } from "../puente/puente.prueba";
import { usarNuevo } from "./nuevo";
import { usarProyecto } from "./proyecto";
import { usarRitmo } from "./ritmo";

const VALS = { numerador: 3, denominador: 4 };
const proyecto = (ritmo: Ritmo | null): Proyecto => ({
  onda: { direccion: "http://x/medios/onda", tramos_por_segundo: 200 },
  partitura: { ritmo, notas: [] },
  deteccion: ritmo ? "encontrado" : "sin_pulso",
  cancion: { nombre: "pista 03", audio: "http://x/medios/a", duracion: 60, sha256: "ab" },
  escena: { titulo: "pista 03", duracion: 60, tubos: [], golpes: [], pulsos: [], compases: [] },
});
const estado = () => usarNuevo.getState();
const elegida = (nombre: string) => ({ id: `id de ${nombre}`, nombre, archivo: `${nombre}.mp3` });
const importar_cancion = vi.fn(() => bien({ job_id: "1" }));

const preparar = (api: Partial<ApiPuente> = {}) =>
  publicar({
    elegir_cancion: () => bien({ cancion: elegida("pista 03") }),
    importar_cancion,
    consultar_trabajo: () => bien(trabajo({ estado: "completado", resultado: proyecto(null) })),
    ...api,
  });

beforeEach(() => {
  usarProyecto.setState(usarProyecto.getInitialState(), true);
  usarNuevo.setState(usarNuevo.getInitialState(), true);
  importar_cancion.mockClear();
  vi.stubGlobal("AudioContext", ContextoSimulado);
  vi.stubGlobal("fetch", async () => new Response(new ArrayBuffer(8)));
  preparar();
  estado().abrir();
});

test("crea el proyecto con el nombre, la canción y el compás elegidos", async () => {
  estado().ponerNombre("Vals de 3.º");
  estado().ponerCompas(VALS);
  // Sin canción no hay nada que crear.
  await estado().crear();
  expect(importar_cancion).not.toHaveBeenCalled();
  await estado().elegirCancion();
  await estado().crear();
  expect(importar_cancion).toHaveBeenCalledWith("id de pista 03", VALS);
  expect(usarProyecto.getState().titulo).toBe("Vals de 3.º");
  // No se ha encontrado el ritmo, pero el compás ya se sabe.
  expect(usarRitmo.getState().preparado).toMatchObject(VALS);
  expect(estado().abierto).toBe(false);
});

test("propone el nombre de la canción, sin tocar el que se haya escrito", async () => {
  await estado().elegirCancion();
  expect(estado().nombre).toBe("pista 03");
  preparar({ elegir_cancion: () => bien({ cancion: elegida("Otra") }) });
  await estado().elegirCancion();
  expect(estado().nombre).toBe("Otra");
  estado().ponerNombre("Mía");
  preparar();
  await estado().elegirCancion();
  expect(estado()).toMatchObject({ nombre: "Mía", cancion: { nombre: "pista 03" } });
  preparar({ elegir_cancion: () => bien({ cancion: null }) });
  await estado().elegirCancion();
  expect(estado().cancion?.nombre).toBe("pista 03");
});

test("si la canción no vale, se puede elegir otra sin escribirlo todo otra vez", async () => {
  const error = { codigo: "audio_danado", mensaje: "Está dañado.", solucion: "Busca otra copia." };
  preparar({ consultar_trabajo: () => bien(trabajo({ estado: "error", error })) });
  estado().ponerNombre("Mía");
  await estado().elegirCancion();
  await estado().crear();
  expect(estado()).toMatchObject({ abierto: true, nombre: "Mía" });
  expect(usarProyecto.getState().error).toEqual(error);
  preparar();
  await estado().elegirCancion();
  expect(usarProyecto.getState().error).toBeNull();
  await estado().crear();
  expect(estado().abierto).toBe(false);
});

test("al volver a abrirlo está vacío, y cerrarlo no quita lo que hay abierto", async () => {
  await estado().elegirCancion();
  await estado().crear();
  const abierto = usarProyecto.getState().proyecto;
  estado().abrir();
  expect(estado()).toMatchObject({ nombre: "", cancion: null });
  estado().cerrar();
  expect(estado().abierto).toBe(false);
  expect(usarProyecto.getState().proyecto).toBe(abierto);
});
