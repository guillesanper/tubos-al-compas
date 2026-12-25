import { create } from "zustand";
import { abrirComparador, leerAudio } from "../audio/abrir";
import type { Comparador, Version } from "../audio/comparador";
import { tomarTurno } from "../audio/turno";
import type {
  AudioImportado,
  AudioTransportado,
  ErrorApi,
  Trabajo,
  VarianteTransporte,
} from "../puente/contratos";
import { comoErrorApi, llamar, seguirTrabajo } from "../puente/puente";
import { usarImportacion } from "./importacion";

export const SEMITONOS_MAXIMOS = 12;

/** Lo que se pide a Rubber Band. */
interface Ajuste {
  semitonos: number;
  variante: VarianteTransporte;
}

interface Estado extends Ajuste {
  /** La canción abierta. Se conserva si la siguiente no se puede abrir. */
  cancion: AudioImportado | null;
  comparador: Comparador | null;
  /** Nulo mientras solo está el original. */
  resultado: AudioTransportado | null;
  /** Cuál de las dos se oye. */
  version: Version;
  /** «Eligiendo» dura desde que se abre el diálogo hasta que la canción se puede oír. */
  fase: "parada" | "eligiendo" | "transportando";
  trabajo: Trabajo | null;
  cancelado: boolean;
  error: ErrorApi | null;
  sonando: boolean;
  /** Instante en el que está la pausa. En marcha manda el reloj del audio. */
  pausa: number;
  elegirCancion: () => Promise<void>;
  ajustar: (cambios: Partial<Ajuste>) => void;
  transportar: () => Promise<void>;
  cancelar: () => Promise<void>;
  restaurar: () => void;
  escuchar: (version: Version) => void;
  reproducir: () => void;
  pausar: () => void;
  detener: () => void;
  buscar: (t: number) => void;
}

const SIN_TRANSPORTAR = { semitonos: 0, resultado: null, version: "original" } as const;

export const usarTransporte = create<Estado>()((poner, leer) => ({
  ...SIN_TRANSPORTAR,
  cancion: null,
  comparador: null,
  variante: "r3",
  fase: "parada",
  trabajo: null,
  cancelado: false,
  error: null,
  sonando: false,
  pausa: 0,

  elegirCancion: async () => {
    if (leer().fase !== "parada") return;
    poner({ fase: "eligiendo", error: null, cancelado: false });
    const anterior = usarImportacion.getState().importado;
    try {
      await usarImportacion.getState().importar();
      const cancion = usarImportacion.getState().importado;
      if (!cancion || cancion === anterior) return;
      const comparador = await abrirComparador(cancion.audio);
      void leer().comparador?.cerrar().catch(console.error);
      poner({ ...SIN_TRANSPORTAR, cancion, comparador, trabajo: null, sonando: false, pausa: 0 });
    } catch (fallo) {
      poner({ error: comoErrorApi(fallo) });
    } finally {
      poner({ fase: "parada" });
    }
  },

  ajustar: (cambios) => poner(cambios),

  transportar: async () => {
    const { cancion, comparador, semitonos, variante, fase } = leer();
    if (!cancion || !comparador || fase !== "parada") return;
    if (semitonos === 0) return leer().restaurar();
    poner({ fase: "transportando", trabajo: null, cancelado: false, error: null });
    try {
      // Siempre desde la canción importada, nunca desde el resultado anterior.
      const { job_id } = await llamar((api) =>
        api.transportar_cancion(cancion.audio, semitonos, variante),
      );
      const final = await seguirTrabajo(job_id, (trabajo) => poner({ trabajo }));
      if (final.estado === "completado") {
        const resultado = final.resultado as AudioTransportado;
        comparador.ponerTransportada(await leerAudio(comparador.contexto, resultado.audio));
        poner({ resultado, version: "transportada" });
      } else {
        poner({ cancelado: final.estado === "cancelado", error: final.error });
      }
    } catch (fallo) {
      poner({ error: comoErrorApi(fallo) });
    } finally {
      poner({ fase: "parada" });
    }
  },

  cancelar: async () => {
    const { trabajo, fase } = leer();
    if (!trabajo || fase !== "transportando") return;
    try {
      await llamar((api) => api.cancelar_trabajo(trabajo.job_id));
    } catch (fallo) {
      poner({ error: comoErrorApi(fallo) });
    }
  },

  restaurar: () => {
    if (leer().fase !== "parada") return;
    leer().comparador?.ponerTransportada(null);
    poner({ ...SIN_TRANSPORTAR, cancelado: false, error: null });
  },

  escuchar: (version) => {
    const { comparador, resultado } = leer();
    if (!comparador || (version === "transportada" && !resultado)) return;
    comparador.escuchar(version);
    poner({ version });
  },

  reproducir: () => {
    const { comparador, sonando, pausa, pausar } = leer();
    if (!comparador || sonando) return;
    tomarTurno(pausar);
    comparador.reproducir(pausa < comparador.duracion ? pausa : 0);
    poner({ sonando: true });
  },

  pausar: () => {
    const { comparador, sonando } = leer();
    if (!comparador || !sonando) return;
    const pausa = comparador.posicion();
    comparador.callar();
    poner({ sonando: false, pausa });
  },

  detener: () => {
    leer().comparador?.callar();
    poner({ sonando: false, pausa: 0 });
  },

  buscar: (t) => {
    const { comparador, sonando } = leer();
    if (!comparador) return;
    const pausa = Math.min(comparador.duracion, Math.max(0, t));
    if (sonando) comparador.reproducir(pausa);
    else poner({ pausa });
  },
}));

/** Instante de la canción que se oye, sea cual sea la versión. */
export function leerInstante(): number {
  const { comparador, sonando, pausa } = usarTransporte.getState();
  return sonando && comparador ? comparador.posicion() : pausa;
}
