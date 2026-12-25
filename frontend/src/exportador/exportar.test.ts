import { afterEach, beforeEach, expect, test, vi } from "vitest";
import type { ErrorApi, Escena, Trabajo } from "../puente/contratos";
import { bien, publicar, trabajo } from "../puente/puente.prueba";
import { exportarVideo } from "./exportar";
import type { Encargo, Mensaje } from "./mensajes";

const simulado = vi.hoisted(() => ({ admiteH264: vi.fn() }));
vi.mock("./compatibilidad", () => ({ admiteH264: simulado.admiteH264 }));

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

const codificacion = { job_id: "7", direccion: "http://127.0.0.1:1/clave/entradas/1" };
const recibido = { ...recepcion, tamano: 50 };
const codificar = vi.fn((..._: number[]) => bien(codificacion));
const cancelar = vi.fn((_: string) => bien(trabajo({})));
/** Lo que responde el backend sobre el trabajo de FFmpeg. */
let ffmpeg: Partial<Trabajo>;

const empezar = async (opciones: Partial<Parameters<typeof exportarVideo>[0]> = {}) => {
  const exportacion = exportarVideo({ escena, anticipacion: 1.5, fondo: "blanco", formato, ...opciones });
  exportacion.catch(() => {});
  await vi.waitFor(() => expect(WorkerSimulado.ultimo).not.toBeNull());
  return { exportacion, trabajador: WorkerSimulado.ultimo! };
};

beforeEach(() => {
  WorkerSimulado.ultimo = null;
  pedir.mockClear();
  abrir.mockClear();
  codificar.mockClear();
  cancelar.mockClear();
  simulado.admiteH264.mockResolvedValue(true);
  ffmpeg = { estado: "completado", resultado: recibido };
  vi.stubGlobal("Worker", WorkerSimulado);
  vi.stubGlobal("fetch", pedir);
  vi.spyOn(console, "warn").mockImplementation(() => {});
  vi.spyOn(console, "error").mockImplementation(() => {});
  publicar({
    abrir_recepcion_video: abrir,
    codificar_video: codificar,
    cancelar_trabajo: cancelar,
    consultar_trabajo: () => bien(trabajo(ffmpeg)),
  });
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
    via: "webcodecs",
    escena,
    anticipacion: 1.5,
    fondo: "blanco",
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
  const exportacion = exportarVideo({
    escena,
    anticipacion: 2,
    fondo: "oscuro",
    formato,
    senal: AbortSignal.abort(),
  });
  await expect(exportacion).rejects.toThrow();
  expect(abrir).not.toHaveBeenCalled();
});

test("un fallo del envío llega explicado, borra lo recibido y no cambia de vía", async () => {
  const error = { codigo: "video_sin_espacio", mensaje: "No hay.", solucion: "Haz esto." };
  const { exportacion, trabajador } = await empezar();
  trabajador.onmessage!({ data: { tipo: "error", error } });
  await expect(exportacion).rejects.toMatchObject({ detalle: error });
  esperarLimpieza(trabajador);
  expect(codificar).not.toHaveBeenCalled();
});

test("si el worker no arranca, lo dice", async () => {
  const { exportacion, trabajador } = await empezar();
  trabajador.onerror!({});
  await expect(exportacion).rejects.toMatchObject({
    detalle: { codigo: "exportacion_no_arranca" },
  });
  esperarLimpieza(trabajador);
});

const terminar = (trabajador: WorkerSimulado) =>
  trabajador.onmessage!({ data: { tipo: "terminado", video: { fotogramas: 76, tamano: 9 } } });
const fallar = (trabajador: WorkerSimulado, codigo: string) => {
  const error: ErrorApi = { codigo, mensaje: "Qué.", solucion: "Cómo." };
  trabajador.onmessage!({ data: { tipo: "error", error } });
};

test("sin H.264 usa FFmpeg y entrega lo mismo", async () => {
  simulado.admiteH264.mockResolvedValue(false);
  const alElegirVia = vi.fn();
  const { exportacion, trabajador } = await empezar({ alElegirVia });
  expect(codificar).toHaveBeenCalledExactlyOnceWith(1280, 720, 30, 76);
  expect(trabajador.postMessage).toHaveBeenCalledWith({
    via: "ffmpeg",
    escena,
    anticipacion: 1.5,
    fondo: "blanco",
    formato,
    direccion: codificacion.direccion,
  });
  terminar(trabajador);
  expect(await exportacion).toEqual({ id: recibido.id, fotogramas: 76, tamano: 50 });
  expect(alElegirVia.mock.calls).toEqual([["ffmpeg"]]);
  expect(abrir).not.toHaveBeenCalled();
  expect(cancelar).not.toHaveBeenCalled();
});

test.each(["h264_no_disponible", "exportacion_fallida"])(
  "si H.264 falla con %s, borra lo hecho y empieza con FFmpeg",
  async (codigo) => {
    const alElegirVia = vi.fn();
    const { exportacion, trabajador } = await empezar({ alElegirVia });
    fallar(trabajador, codigo);
    await vi.waitFor(() => expect(WorkerSimulado.ultimo).not.toBe(trabajador));
    esperarLimpieza(trabajador);
    terminar(WorkerSimulado.ultimo!);
    expect(await exportacion).toMatchObject({ id: recibido.id, tamano: 50 });
    expect(alElegirVia.mock.calls).toEqual([["webcodecs"], ["ffmpeg"]]);
  },
);

test("cancelar con FFmpeg termina el worker y espera al trabajo", async () => {
  simulado.admiteH264.mockResolvedValue(false);
  ffmpeg = { estado: "en_curso" };
  const control = new AbortController();
  const { exportacion, trabajador } = await empezar({ senal: control.signal });
  let acabada = false;
  exportacion.catch(() => (acabada = true));
  control.abort();
  await vi.waitFor(() => expect(cancelar).toHaveBeenCalledWith("7"));
  expect(trabajador.terminate).toHaveBeenCalled();
  expect(acabada).toBe(false);
  ffmpeg = { estado: "cancelado" };
  await expect(exportacion).rejects.toBe(control.signal.reason);
  expect(pedir).not.toHaveBeenCalled();
});

test("cancelar cuando FFmpeg ya ha terminado borra el vídeo", async () => {
  simulado.admiteH264.mockResolvedValue(false);
  const control = new AbortController();
  const { exportacion } = await empezar({ senal: control.signal });
  control.abort();
  await expect(exportacion).rejects.toBe(control.signal.reason);
  expect(pedir).toHaveBeenCalledExactlyOnceWith(recibido.direccion, { method: "DELETE" });
});

test("si FFmpeg falla, cuenta su motivo y no el del envío", async () => {
  simulado.admiteH264.mockResolvedValue(false);
  const error = { codigo: "codificacion_fallida", mensaje: "No queda espacio.", solucion: "Libera." };
  ffmpeg = { estado: "error", error };
  const { exportacion, trabajador } = await empezar();
  fallar(trabajador, "video_no_enviado");
  await expect(exportacion).rejects.toMatchObject({ detalle: error });
});

test("si falla el dibujo, cancela FFmpeg y cuenta ese fallo", async () => {
  simulado.admiteH264.mockResolvedValue(false);
  ffmpeg = { estado: "cancelado" };
  const { exportacion, trabajador } = await empezar();
  fallar(trabajador, "exportacion_fallida");
  await expect(exportacion).rejects.toMatchObject({ detalle: { codigo: "exportacion_fallida" } });
  expect(cancelar).toHaveBeenCalledWith("7");
});
