import { beforeEach, expect, test, vi } from "vitest";
import { ContextoSimulado } from "../audio/contexto.prueba";
import type { ApiPuente } from "../puente/contratos";
import { bien, publicar, trabajo } from "../puente/puente.prueba";
import { usarGuardado } from "./guardado";
import { usarImportacion } from "./importacion";
import { leerInstante, usarTransporte } from "./transporte";

const CANCION = { nombre: "Canción", audio: "http://x/medios/1", duracion: 60, sha256: "ab" };
const RESULTADO = {
  audio: "http://x/medios/2",
  duracion: 60,
  semitonos: 2,
  variante: "r3" as const,
};
const estado = () => usarTransporte.getState();

/** Un backend en el que cada trabajo termina con lo que se le diga. */
function preparar(resultados: Record<string, object>, api: Partial<ApiPuente> = {}) {
  publicar({
    importar_cancion: () => bien({ job_id: "importacion" }),
    transportar_cancion: vi.fn(() => bien({ job_id: "transporte" })),
    guardar_audio: vi.fn(() => bien({ job_id: "guardado" })),
    consultar_trabajo: (id) =>
      bien(trabajo({ estado: "completado", progreso: 1, resultado: resultados[id] })),
    ...api,
  });
}

beforeEach(async () => {
  usarTransporte.setState(usarTransporte.getInitialState(), true);
  usarImportacion.setState(usarImportacion.getInitialState(), true);
  usarGuardado.setState(usarGuardado.getInitialState(), true);
  vi.stubGlobal("AudioContext", ContextoSimulado);
  vi.spyOn(ContextoSimulado.prototype, "decodeAudioData").mockResolvedValue({ duration: 60 });
  vi.stubGlobal("fetch", vi.fn(async () => new Response(new ArrayBuffer(8))));
  preparar({ importacion: { ...CANCION } });
  await estado().elegirCancion();
  preparar({ importacion: { ...CANCION, nombre: "Otra" }, transporte: RESULTADO });
});

async function transportar() {
  estado().ajustar({ semitonos: 2 });
  await estado().transportar();
}

test("transporta la canción importada y pasa a oír el resultado", async () => {
  await transportar();
  expect(estado()).toMatchObject({ resultado: RESULTADO, version: "transportada", error: null });
  await estado().transportar();
  // La segunda vez también parte del original, no del resultado.
  const { transportar_cancion } = window.pywebview!.api!;
  expect(transportar_cancion).toHaveBeenLastCalledWith(CANCION.audio, 2, "r3");
});

test("comparar no cambia el instante", async () => {
  await transportar();
  estado().reproducir();
  ContextoSimulado.ultimo.currentTime += 12;
  const antes = leerInstante();
  estado().escuchar("original");
  expect(estado().version).toBe("original");
  expect(leerInstante()).toBe(antes);
  estado().pausar();
  expect(estado()).toMatchObject({ sonando: false, pausa: antes });
});

test("restaurar vuelve al original sin llamar al backend", async () => {
  await transportar();
  estado().restaurar();
  expect(estado()).toMatchObject({ semitonos: 0, resultado: null, version: "original" });
  await estado().transportar();
  expect(window.pywebview!.api!.transportar_cancion).toHaveBeenCalledTimes(1);
});

test("otra canción empieza de cero, y cerrar el diálogo no cambia nada", async () => {
  await transportar();
  const { resultado } = estado();
  preparar({}, { importar_cancion: () => bien({ job_id: null }) });
  await estado().elegirCancion();
  expect(estado()).toMatchObject({ resultado, fase: "parada" });
  preparar({ importacion: { ...CANCION, nombre: "Otra" } });
  await estado().elegirCancion();
  expect(estado()).toMatchObject({ cancion: { nombre: "Otra" }, resultado: null, semitonos: 0 });
});

test("si falla, conserva el resultado anterior y muestra el error", async () => {
  await transportar();
  const error = { codigo: "x", mensaje: "No.", solucion: "Repite." };
  preparar({}, { consultar_trabajo: () => bien(trabajo({ estado: "error", error })) });
  estado().ajustar({ semitonos: 3 });
  await estado().transportar();
  expect(estado()).toMatchObject({ resultado: RESULTADO, error, fase: "parada" });
});

test("guarda el resultado con un nombre que dice el tono", async () => {
  await transportar();
  const elegir_destino_audio = vi.fn(() => bien({ destino: { id: "d", ruta: "C:\\x.wav" } }));
  const guardado = { ruta: "C:\\x.wav", tamano: 5 };
  preparar({ guardado }, { elegir_destino_audio });
  await usarGuardado.getState().guardar();
  expect(elegir_destino_audio).toHaveBeenCalledWith("Canción (+2)");
  expect(window.pywebview!.api!.guardar_audio).toHaveBeenCalledWith(RESULTADO.audio, "d");
  expect(usarGuardado.getState()).toMatchObject({ guardado, ocupado: false });
  estado().restaurar();
  expect(usarGuardado.getState().guardado).toBeNull();
});
