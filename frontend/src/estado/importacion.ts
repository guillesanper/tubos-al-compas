import { create } from "zustand";
import type { AudioImportado, ErrorApi, Trabajo } from "../puente/contratos";
import { comoErrorApi, llamar, seguirTrabajo } from "../puente/puente";

interface Estado {
  /** La última canción importada. Se conserva si la siguiente falla o se cancela. */
  importado: AudioImportado | null;
  trabajo: Trabajo | null;
  /** Desde que se abre el diálogo hasta que termina el trabajo. */
  ocupada: boolean;
  error: ErrorApi | null;
  importar: () => Promise<void>;
  cancelar: () => Promise<void>;
}

export const usarImportacion = create<Estado>()((poner, leer) => ({
  importado: null,
  trabajo: null,
  ocupada: false,
  error: null,

  importar: async () => {
    if (leer().ocupada) return;
    poner({ ocupada: true, trabajo: null, error: null });
    try {
      const { job_id } = await llamar((api) => api.importar_cancion());
      if (job_id === null) return;
      const final = await seguirTrabajo(job_id, (trabajo) => poner({ trabajo }));
      if (final.estado === "completado") poner({ importado: final.resultado as AudioImportado });
      poner({ error: final.error });
    } catch (fallo) {
      poner({ error: comoErrorApi(fallo) });
    } finally {
      poner({ ocupada: false });
    }
  },

  cancelar: async () => {
    const { trabajo, ocupada } = leer();
    if (!trabajo || !ocupada) return;
    try {
      await llamar((api) => api.cancelar_trabajo(trabajo.job_id));
    } catch (fallo) {
      poner({ error: comoErrorApi(fallo) });
    }
  },
}));
