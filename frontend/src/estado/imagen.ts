import { create } from "zustand";
import { VELO_INICIAL } from "../motor-animacion/imagen";
import type { ErrorApi, ImagenFondo, Trabajo } from "../puente/contratos";
import { leerImagen } from "../puente/imagen";
import { comoErrorApi, llamar, seguirTrabajo } from "../puente/puente";
import { usarProyecto } from "./proyecto";

/** La imagen puesta está en `usarProyecto`, con lo demás de la canción. Aquí, cómo se elige. */
interface Estado {
  /** Desde que se abre el diálogo hasta que se ve. */
  eligiendo: boolean;
  trabajo: Trabajo | null;
  error: ErrorApi | null;
  /** Pone una imagen o cambia la que hay, que se queda si algo falla. */
  elegir: () => Promise<void>;
  cancelar: () => Promise<void>;
  quitar: () => void;
  ajustarVelo: (velo: number) => void;
}

export const usarImagen = create<Estado>()((poner, leer) => ({
  eligiendo: false,
  trabajo: null,
  error: null,

  elegir: async () => {
    if (leer().eligiendo) return;
    const { apertura } = usarProyecto.getState();
    /** Si mientras tanto se abre otra canción, la imagen no es para ella. */
    const sigueAbierta = () => usarProyecto.getState().apertura === apertura;
    poner({ eligiendo: true, trabajo: null, error: null });
    try {
      const { job_id } = await llamar((api) => api.elegir_imagen());
      if (job_id === null) return;
      const final = await seguirTrabajo(job_id, (trabajo) => poner({ trabajo }));
      if (final.estado !== "completado") {
        if (sigueAbierta()) poner({ error: final.error });
        return;
      }
      const { direccion, ...datos } = final.resultado as ImagenFondo;
      const mapa = await leerImagen(direccion);
      if (!sigueAbierta()) return;
      const { imagen, ponerImagen } = usarProyecto.getState();
      ponerImagen({ ...datos, mapa, velo: imagen?.velo ?? VELO_INICIAL });
    } catch (fallo) {
      if (sigueAbierta()) poner({ error: comoErrorApi(fallo) });
    } finally {
      poner({ eligiendo: false });
    }
  },

  cancelar: async () => {
    const { trabajo, eligiendo } = leer();
    if (!trabajo || !eligiendo) return;
    try {
      await llamar((api) => api.cancelar_trabajo(trabajo.job_id));
    } catch (fallo) {
      poner({ error: comoErrorApi(fallo) });
    }
  },

  quitar: () => {
    poner({ error: null });
    usarProyecto.getState().ponerImagen(null);
  },

  ajustarVelo: (velo) => {
    const { imagen, ponerImagen } = usarProyecto.getState();
    if (imagen) ponerImagen({ ...imagen, velo });
  },
}));

// Lo que se dice de una imagen no vale para la canción siguiente.
usarProyecto.subscribe((ahora, antes) => {
  if (ahora.apertura !== antes.apertura) usarImagen.setState({ error: null });
});
