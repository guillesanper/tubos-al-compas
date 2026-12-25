import { create } from "zustand";
import { leerAudio } from "../audio/abrir";
import type { Version } from "../audio/reproductor";
import type {
  AudioTransportado,
  ErrorApi,
  Trabajo,
  VarianteTransporte,
} from "../puente/contratos";
import { comoErrorApi, llamar, seguirTrabajo } from "../puente/puente";
import { usarProyecto } from "./proyecto";

export const SEMITONOS_MAXIMOS = 12;

/** Lo que se pide a Rubber Band. */
interface Ajuste {
  semitonos: number;
  variante: VarianteTransporte;
}

interface Estado extends Ajuste {
  /** Nulo mientras solo está el original. */
  resultado: AudioTransportado | null;
  /** Cuál de las dos se oye. Es también la que lleva el vídeo. */
  version: Version;
  transportando: boolean;
  trabajo: Trabajo | null;
  cancelado: boolean;
  error: ErrorApi | null;
  ajustar: (cambios: Partial<Ajuste>) => void;
  transportar: () => Promise<void>;
  /** Pasa a oír la canción en ese tono, y las notas con ella. */
  cambiarA: (semitonos: number) => Promise<void>;
  cancelar: () => Promise<void>;
  restaurar: () => void;
  escuchar: (version: Version) => void;
}

const SIN_TRANSPORTAR = {
  semitonos: 0,
  resultado: null,
  version: "original",
  trabajo: null,
  cancelado: false,
  error: null,
} as const;

export const usarTransporte = create<Estado>()((poner, leer) => ({
  ...SIN_TRANSPORTAR,
  variante: "r3",
  transportando: false,

  ajustar: (cambios) => poner(cambios),

  transportar: async () => {
    const { proyecto, reproductor } = usarProyecto.getState();
    const { semitonos, variante, transportando } = leer();
    if (!proyecto || !reproductor || transportando) return;
    if (semitonos === 0) return leer().restaurar();
    // Si mientras tanto se abre otra canción, lo que salga ya no es de ella.
    const sigueAbierta = () => usarProyecto.getState().reproductor === reproductor;
    poner({ transportando: true, trabajo: null, cancelado: false, error: null });
    try {
      // Siempre desde la canción original, nunca desde el resultado anterior.
      const { job_id } = await llamar((api) =>
        api.transportar_cancion(proyecto.cancion.audio, semitonos, variante),
      );
      const final = await seguirTrabajo(job_id, (trabajo) => poner({ trabajo }));
      if (!sigueAbierta()) return;
      if (final.estado === "completado") {
        const resultado = final.resultado as AudioTransportado;
        const audio = await leerAudio(reproductor.contexto, resultado.audio);
        if (!sigueAbierta()) return;
        reproductor.ponerTransportada(audio);
        poner({ resultado, version: "transportada" });
        usarProyecto.getState().ponerTono(resultado.semitonos);
      } else {
        poner({ cancelado: final.estado === "cancelado", error: final.error });
      }
    } catch (fallo) {
      if (sigueAbierta()) poner({ error: comoErrorApi(fallo) });
    } finally {
      poner({ transportando: false });
    }
  },

  cambiarA: async (semitonos) => {
    const { transportando, resultado } = leer();
    if (transportando) return;
    poner({ semitonos });
    if (semitonos !== 0 && resultado?.semitonos === semitonos) leer().escuchar("transportada");
    else await leer().transportar();
  },

  cancelar: async () => {
    const { trabajo, transportando } = leer();
    if (!trabajo || !transportando) return;
    try {
      await llamar((api) => api.cancelar_trabajo(trabajo.job_id));
    } catch (fallo) {
      poner({ error: comoErrorApi(fallo) });
    }
  },

  restaurar: () => {
    if (leer().transportando) return;
    usarProyecto.getState().reproductor?.ponerTransportada(null);
    poner(SIN_TRANSPORTAR);
    usarProyecto.getState().ponerTono(0);
  },

  escuchar: (version) => {
    const { reproductor } = usarProyecto.getState();
    const { resultado } = leer();
    if (!reproductor || (version === "transportada" && !resultado)) return;
    reproductor.escuchar(version);
    poner({ version });
    usarProyecto.getState().ponerTono(version === "transportada" ? resultado!.semitonos : 0);
  },
}));

usarProyecto.subscribe((ahora, antes) => {
  if (ahora.reproductor === antes.reproductor) return;
  usarTransporte.setState(SIN_TRANSPORTAR);
  const { guardado } = ahora.apertura;
  const tono = guardado?.contenido.tono;
  if (!tono) return;
  usarTransporte.setState({
    semitonos: tono.semitonos,
    variante: tono.variante,
    resultado: guardado.transporte,
    version: tono.se_oye ? "transportada" : "original",
  });
});

/** Dirección del audio que se oye, para que el vídeo lleve el mismo. */
export function leerAudioElegido(): string | null {
  const { version, resultado } = usarTransporte.getState();
  if (version === "transportada" && resultado) return resultado.audio;
  return usarProyecto.getState().proyecto?.cancion.audio ?? null;
}
