import { beforeEach, expect, test, vi } from "vitest";
import { ContextoSimulado } from "../audio/contexto.prueba";
import type { ApiPuente, Escena } from "../puente/contratos";
import { bien, NUEVO, publicar, trabajo } from "../puente/puente.prueba";
import { usarGuardado } from "./guardado";
import { usarProyecto } from "./proyecto";
import { leerPosicion, usarReproduccion } from "./reproduccion";
import { leerAudioElegido, usarTransporte } from "./transporte";

const CANCION = { nombre: "Canción", audio: "http://x/medios/1", duracion: 60, sha256: "ab" };
const escena = { titulo: "Canción", duracion: 60, tubos: [] } as unknown as Escena;
const onda = { direccion: "http://x/medios/onda", tramos_por_segundo: 200 };
const PROYECTO = { cancion: CANCION, escena, onda };
const OTRO = { cancion: { ...CANCION, nombre: "Otra" }, escena, onda };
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
  usarReproduccion.setState(usarReproduccion.getInitialState(), true);
  usarProyecto.setState(usarProyecto.getInitialState(), true);
  usarGuardado.setState(usarGuardado.getInitialState(), true);
  vi.stubGlobal("AudioContext", ContextoSimulado);
  vi.spyOn(ContextoSimulado.prototype, "decodeAudioData").mockResolvedValue({ duration: 60 });
  vi.stubGlobal("fetch", vi.fn(async () => new Response(new ArrayBuffer(8))));
  preparar({ importacion: PROYECTO });
  await usarProyecto.getState().crear(...NUEVO);
  preparar({ importacion: OTRO, transporte: RESULTADO });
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
  usarReproduccion.getState().reproducir();
  ContextoSimulado.ultimo.currentTime += 12;
  const antes = leerPosicion();
  estado().escuchar("original");
  expect(estado().version).toBe("original");
  expect(leerPosicion()).toBe(antes);
  usarReproduccion.getState().pausar();
  expect(leerPosicion()).toBe(antes);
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
  preparar({}, { abrir_proyecto: () => bien({ job_id: null }) });
  await usarProyecto.getState().abrirProyecto();
  expect(estado().resultado).toBe(resultado);
  preparar({ importacion: OTRO });
  await usarProyecto.getState().crear(...NUEVO);
  expect(usarProyecto.getState().proyecto).toBe(OTRO);
  expect(estado()).toMatchObject({ resultado: null, version: "original", semitonos: 0 });
});

test("si falla, conserva el resultado anterior y muestra el error", async () => {
  await transportar();
  const error = { codigo: "x", mensaje: "No.", solucion: "Repite." };
  preparar({}, { consultar_trabajo: () => bien(trabajo({ estado: "error", error })) });
  estado().ajustar({ semitonos: 3 });
  await estado().transportar();
  expect(estado()).toMatchObject({ resultado: RESULTADO, error, transportando: false });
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

test("el vídeo lleva la versión que se está oyendo", async () => {
  expect(leerAudioElegido()).toBe(CANCION.audio);
  await transportar();
  expect(leerAudioElegido()).toBe(RESULTADO.audio);
  estado().escuchar("original");
  expect(leerAudioElegido()).toBe(CANCION.audio);
});

test("un transporte que acaba tarde no cambia la canción que se ha abierto después", async () => {
  let terminar = () => {};
  const espera = new Promise<void>((resolver) => (terminar = resolver));
  const { consultar_trabajo } = window.pywebview!.api!;
  window.pywebview!.api!.consultar_trabajo = async (id) => {
    if (id === "transporte") await espera;
    return consultar_trabajo!(id);
  };
  const transporte = transportar();
  await usarProyecto.getState().crear(...NUEVO);
  terminar();
  await transporte;
  expect(usarProyecto.getState().proyecto).toBe(OTRO);
  expect(estado()).toMatchObject({ resultado: null, version: "original", transportando: false });
});

test("cambiar de tono con un botón transporta, y al volver a él no repite el trabajo", async () => {
  await estado().cambiarA(2);
  expect(estado()).toMatchObject({ semitonos: 2, version: "transportada" });
  expect(usarProyecto.getState().semitonos).toBe(2);
  estado().escuchar("original");
  await estado().cambiarA(2);
  expect(estado().version).toBe("transportada");
  expect(window.pywebview!.api!.transportar_cancion).toHaveBeenCalledTimes(1);
  await estado().cambiarA(0);
  expect(usarProyecto.getState().semitonos).toBe(0);
});
