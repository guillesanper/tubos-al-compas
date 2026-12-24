import { afterEach, beforeEach, expect, test, vi } from "vitest";
import type { Escena } from "../puente/contratos";
import { bien, publicar } from "../puente/puente.prueba";
import { exportarVideo } from "./exportar";
import type { Encargo, Mensaje } from "./mensajes";

class WorkerSimulado {
  static ultimo: WorkerSimulado | null = null;
  onmessage: ((evento: { data: Mensaje }) => void) | null = null;
  onerror: ((evento: unknown) => void) | null = null;
  postMessage = vi.fn<(encargo: Encargo) => void>();
  terminate = vi.fn();
  constructor() {
    WorkerSimulado.ultimo = this;
  }
}

const recepcion = { id: "recepciones/1", direccion: "http://127.0.0.1:1/clave/recepciones/1" };
const escena = { titulo: "Prueba", duracion: 1 } as Escena;
const formato = { ancho: 1280, alto: 720, fps: 30 } as const;
const pedir = vi.fn(async (..._: Parameters<typeof fetch>) => new Response(null, { status: 204 }));
const abrir = vi.fn(() => bien(recepcion));

const empezar = async (opciones: Partial<Parameters<typeof exportarVideo>[0]> = {}) => {
  const exportacion = exportarVideo({ escena, anticipacion: 1.5, formato, ...opciones });
  exportacion.catch(() => {});
  await vi.waitFor(() => expect(WorkerSimulado.ultimo).not.toBeNull());
  return { exportacion, trabajador: WorkerSimulado.ultimo! };
};

beforeEach(() => {
  WorkerSimulado.ultimo = null;
  pedir.mockClear();
  abrir.mockClear();
  vi.stubGlobal("Worker", WorkerSimulado);
  vi.stubGlobal("fetch", pedir);
  vi.spyOn(console, "error").mockImplementation(() => {});
  publicar({ abrir_recepcion_video: abrir });
});
afterEach(() => vi.restoreAllMocks());

const esperarLimpieza = (trabajador: WorkerSimulado) => {
  expect(trabajador.terminate).toHaveBeenCalled();
  expect(pedir).toHaveBeenCalledExactlyOnceWith(recepcion.direccion, { method: "DELETE" });
};

test("encarga el vídeo, avisa del avance y conserva lo recibido", async () => {
  const alAvanzar = vi.fn();
  const { exportacion, trabajador } = await empezar({ alAvanzar });
  expect(trabajador.postMessage).toHaveBeenCalledWith({
    escena,
    anticipacion: 1.5,
    formato,
    direccion: recepcion.direccion,
  });
  trabajador.onmessage!({ data: { tipo: "avance", hechos: 15, total: 76 } });
  trabajador.onmessage!({ data: { tipo: "terminado", video: { fotogramas: 76, tamano: 9 } } });
  expect(await exportacion).toEqual({ id: recepcion.id, fotogramas: 76, tamano: 9 });
  expect(alAvanzar).toHaveBeenCalledWith(15, 76);
  expect(trabajador.terminate).toHaveBeenCalled();
  expect(pedir).not.toHaveBeenCalled();
});

test("cancelar termina el worker y borra lo recibido", async () => {
  const control = new AbortController();
  const { exportacion, trabajador } = await empezar({ senal: control.signal });
  control.abort();
  await expect(exportacion).rejects.toBe(control.signal.reason);
  esperarLimpieza(trabajador);
});

test("cancelar mientras responde el backend también borra la recepción", async () => {
  const control = new AbortController();
  abrir.mockImplementationOnce(() => {
    control.abort();
    return bien(recepcion);
  });
  const { exportacion, trabajador } = await empezar({ senal: control.signal });
  await expect(exportacion).rejects.toBe(control.signal.reason);
  esperarLimpieza(trabajador);
});

test("si ya estaba cancelada no pide nada", async () => {
  const exportacion = exportarVideo({ escena, anticipacion: 2, formato, senal: AbortSignal.abort() });
  await expect(exportacion).rejects.toThrow();
  expect(abrir).not.toHaveBeenCalled();
});

test("un fallo del worker llega explicado y borra lo recibido", async () => {
  const error = { codigo: "h264_no_disponible", mensaje: "No hay.", solucion: "Haz esto." };
  const { exportacion, trabajador } = await empezar();
  trabajador.onmessage!({ data: { tipo: "error", error } });
  await expect(exportacion).rejects.toMatchObject({ detalle: error });
  esperarLimpieza(trabajador);
});

test("si el worker no arranca, lo dice", async () => {
  const { exportacion, trabajador } = await empezar();
  trabajador.onerror!({});
  await expect(exportacion).rejects.toMatchObject({
    detalle: { codigo: "exportacion_no_arranca" },
  });
  esperarLimpieza(trabajador);
});
