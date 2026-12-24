import { beforeEach, expect, test, vi } from "vitest";
import type { ApiPuente, Respuesta, Trabajo } from "../puente/contratos";
import { usarAplicacion } from "./aplicacion";

const bien = <T>(datos: T): Promise<Respuesta<T>> =>
  Promise.resolve({ ok: true, datos, error: null });

const trabajo = (cambios: Partial<Trabajo>): Trabajo => ({
  job_id: "1",
  tipo: "comprobacion",
  estado: "en_curso",
  progreso: 0,
  mensaje: "",
  resultado: null,
  error: null,
  ...cambios,
});

function publicar(api: Partial<ApiPuente>) {
  const ventana = Object.assign(new EventTarget(), {
    pywebview: { api: { estado_aplicacion: () => bien({ version: "1", sistema: "x" }), ...api } },
  });
  vi.stubGlobal("window", ventana);
}

beforeEach(() => usarAplicacion.setState(usarAplicacion.getInitialState(), true));

test("conecta con el backend", async () => {
  publicar({});
  await usarAplicacion.getState().conectar();
  expect(usarAplicacion.getState().aplicacion?.version).toBe("1");
});

test("espera al aviso de pywebview", async () => {
  const ventana: EventTarget & { pywebview?: unknown } = new EventTarget();
  vi.stubGlobal("window", ventana);
  const conexion = usarAplicacion.getState().conectar();
  ventana.pywebview = { api: { estado_aplicacion: () => bien({ version: "2", sistema: "x" }) } };
  ventana.dispatchEvent(new Event("pywebviewready"));
  await conexion;
  expect(usarAplicacion.getState().aplicacion?.version).toBe("2");
});

test("sigue el trabajo hasta el resultado", async () => {
  const pasos = [
    trabajo({ progreso: 0.5 }),
    trabajo({
      estado: "completado",
      progreso: 1,
      resultado: { programas: [{ nombre: "ffmpeg", version: "9.1" }] },
    }),
  ];
  publicar({
    comprobar_programas: () => bien({ job_id: "1" }),
    consultar_trabajo: () => bien(pasos.shift()!),
  });
  await usarAplicacion.getState().comprobar();
  const estado = usarAplicacion.getState();
  expect(estado.programas).toEqual([{ nombre: "ffmpeg", version: "9.1" }]);
  expect(estado.comprobando).toBe(false);
  expect(pasos).toHaveLength(0);
});

test("muestra el error del backend y permite reintentar", async () => {
  const error = { codigo: "x", mensaje: "Qué ha pasado.", solucion: "Cómo se arregla." };
  publicar({ comprobar_programas: () => Promise.resolve({ ok: false, datos: null, error }) });
  await usarAplicacion.getState().comprobar();
  expect(usarAplicacion.getState().error).toEqual(error);
  expect(usarAplicacion.getState().comprobando).toBe(false);
});
