/** Solo para las pruebas: un backend simulado. */

import { vi } from "vitest";
import type { ApiPuente, Respuesta, Trabajo } from "./contratos";

export const bien = <T>(datos: T): Promise<Respuesta<T>> =>
  Promise.resolve({ ok: true, datos, error: null });

export const trabajo = (cambios: Partial<Trabajo>): Trabajo => ({
  job_id: "1",
  tipo: "comprobacion",
  estado: "en_curso",
  progreso: 0,
  mensaje: "",
  resultado: null,
  error: null,
  ...cambios,
});

export function publicar(api: Partial<ApiPuente>) {
  const ventana = Object.assign(new EventTarget(), {
    pywebview: { api: { estado_aplicacion: () => bien({ version: "1", sistema: "x" }), ...api } },
  });
  vi.stubGlobal("window", ventana);
}

/** Con lo que se crea un proyecto cuando da igual cuál sea. */
export const NUEVO = ["cancion", "", { numerador: 4, denominador: 4 }] as const;
