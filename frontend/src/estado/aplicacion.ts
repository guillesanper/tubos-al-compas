import { create } from "zustand";
import type {
  ErrorApi,
  EstadoAplicacion,
  ProgramaExterno,
  ResultadoComprobacion,
  Trabajo,
} from "../puente/contratos";
import { comoErrorApi, llamar, seguirTrabajo } from "../puente/puente";

interface Estado {
  aplicacion: EstadoAplicacion | null;
  trabajo: Trabajo | null;
  programas: ProgramaExterno[] | null;
  error: ErrorApi | null;
  comprobando: boolean;
  conectar: () => Promise<void>;
  comprobar: () => Promise<void>;
  cancelar: () => Promise<void>;
}

export const usarAplicacion = create<Estado>()((poner, leer) => ({
  aplicacion: null,
  trabajo: null,
  programas: null,
  error: null,
  comprobando: false,

  conectar: async () => {
    try {
      poner({ aplicacion: await llamar((api) => api.estado_aplicacion()), error: null });
    } catch (fallo) {
      poner({ error: comoErrorApi(fallo) });
    }
  },

  comprobar: async () => {
    if (leer().comprobando) return;
    poner({ comprobando: true, trabajo: null, programas: null, error: null });
    try {
      const { job_id } = await llamar((api) => api.comprobar_programas());
      const final = await seguirTrabajo(job_id, (trabajo) => poner({ trabajo }));
      if (final.estado === "completado") {
        poner({ programas: (final.resultado as ResultadoComprobacion).programas });
      }
      poner({ error: final.error });
    } catch (fallo) {
      poner({ error: comoErrorApi(fallo) });
    } finally {
      poner({ comprobando: false });
    }
  },

  cancelar: async () => {
    const { trabajo, comprobando } = leer();
    if (!trabajo || !comprobando) return;
    try {
      await llamar((api) => api.cancelar_trabajo(trabajo.job_id));
    } catch (fallo) {
      poner({ error: comoErrorApi(fallo) });
    }
  },
}));
