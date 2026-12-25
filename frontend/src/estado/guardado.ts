import { create } from "zustand";
import type { AudioGuardado, ErrorApi, Trabajo } from "../puente/contratos";
import { comoErrorApi, llamar, seguirTrabajo } from "../puente/puente";
import { usarProyecto } from "./proyecto";
import { conSigno } from "./semitonos";
import { usarTransporte } from "./transporte";

interface Estado {
  /** Desde que se abre el diálogo hasta que el archivo está guardado. */
  ocupado: boolean;
  trabajo: Trabajo | null;
  guardado: AudioGuardado | null;
  error: ErrorApi | null;
  /** Guarda el audio transportado donde elija el usuario. */
  guardar: () => Promise<void>;
  cancelar: () => Promise<void>;
}

export const usarGuardado = create<Estado>()((poner, leer) => ({
  ocupado: false,
  trabajo: null,
  guardado: null,
  error: null,

  guardar: async () => {
    const { proyecto } = usarProyecto.getState();
    const { resultado } = usarTransporte.getState();
    if (leer().ocupado || !proyecto || !resultado) return;
    poner({ ocupado: true, trabajo: null, guardado: null, error: null });
    try {
      const { destino } = await llamar((api) =>
        // Con el guion normal, que se escribe con el teclado.
        api.elegir_destino_audio(`${proyecto.cancion.nombre} (${conSigno(resultado.semitonos, "-")})`),
      );
      if (!destino) return;
      const { job_id } = await llamar((api) => api.guardar_audio(resultado.audio, destino.id));
      const final = await seguirTrabajo(job_id, (trabajo) => poner({ trabajo }));
      if (final.estado === "completado") poner({ guardado: final.resultado as AudioGuardado });
      poner({ error: final.error });
    } catch (fallo) {
      poner({ error: comoErrorApi(fallo) });
    } finally {
      poner({ ocupado: false });
    }
  },

  cancelar: async () => {
    const { trabajo, ocupado } = leer();
    if (!trabajo || !ocupado) return;
    try {
      await llamar((api) => api.cancelar_trabajo(trabajo.job_id));
    } catch (fallo) {
      poner({ error: comoErrorApi(fallo) });
    }
  },
}));

// Lo que se dice del último archivo guardado no vale para otro resultado.
usarTransporte.subscribe((ahora, antes) => {
  if (ahora.resultado !== antes.resultado) {
    usarGuardado.setState({ trabajo: null, guardado: null, error: null });
  }
});
