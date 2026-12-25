/** Solo para las pruebas: un lienzo que apunta lo que se dibuja. */

import type { Contexto2D } from "./lienzo";

export type Orden = { nombre: string; args: unknown[]; estado: Record<string, unknown> };

/** Un degradado que se puede comparar: guarda sus medidas y sus colores. */
function crearDegradado(medidas: unknown[]) {
  const paradas: unknown[] = [];
  // La función no se enumera, para poder copiar las órdenes con structuredClone.
  return Object.defineProperty({ medidas, paradas }, "addColorStop", {
    value: (...parada: unknown[]) => paradas.push(parada),
  });
}

/** Contexto que apunta cada orden junto con el estado activo: color, letra, opacidad… */
export function crearContexto(width = 1920, height = 1080) {
  const ordenes: Orden[] = [];
  const estado: Record<string, unknown> = { canvas: { width, height } };
  const contexto = new Proxy(estado, {
    get(objeto, nombre: string) {
      if (nombre in objeto) return objeto[nombre];
      return (...args: unknown[]) => {
        if (nombre === "measureText") return { width: String(args[0]).length * 25 };
        if (/^create.*Gradient$/.test(nombre)) return crearDegradado(args);
        if (nombre === "reset") {
          ordenes.length = 0;
          for (const clave of Object.keys(objeto)) if (clave !== "canvas") delete objeto[clave];
        }
        const { canvas: _, ...activo } = objeto;
        ordenes.push({ nombre, args, estado: activo });
      };
    },
  });
  return { contexto: contexto as unknown as Contexto2D, ordenes };
}
