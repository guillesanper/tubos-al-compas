import { create } from "zustand";
import { anadir, type Limites, type Notas } from "../piano-roll/edicion";
import type {
  ErrorApi,
  MidiGuardado,
  MidiLeido,
  NotasMidi,
  Trabajo,
} from "../puente/contratos";
import { comoErrorApi, llamar, seguirTrabajo } from "../puente/puente";
import { leerLimites, leerNotas, usarNotas } from "./notas";
import { usarProyecto } from "./proyecto";

/** Cuántas notas se quedan fuera o cambian al importar, y por qué. */
export interface Cambios extends Omit<NotasMidi, "notas"> {
  /** Empezarían antes o después que el audio. */
  fuera_de_la_cancion: number;
  /** El piano roll no tiene esa tecla. */
  fuera_del_piano: number;
  /** De las que había, las que sustituye otra igual. */
  pisadas: number;
}

export interface Importado {
  archivo: string;
  notas: number;
  cambios: Cambios;
}

/** Qué se hace con las notas que ya hay. */
export type Modo = "sustituir" | "anadir";

interface Estado {
  /** Desde que se abre el diálogo del sistema hasta que se ha terminado con el archivo. */
  ocupado: "leyendo" | "guardando" | null;
  trabajo: Trabajo | null;
  error: ErrorApi | null;
  /** El archivo del que se está eligiendo la pista. */
  leido: MidiLeido | null;
  /** Su posición en la lista. Es −1 si no se puede importar ninguna. */
  elegida: number;
  /** La elegida, cuando ha llegado. */
  pista: NotasMidi | null;
  importado: Importado | null;
  exportado: MidiGuardado | null;
  elegirArchivo: () => Promise<void>;
  elegirPista: (elegida: number) => Promise<void>;
  /** Escribe las notas de la pista. Es un solo paso al deshacer. */
  importar: (modo: Modo) => void;
  /** Deja de elegir pista, sin importar nada. */
  cerrar: () => void;
  cancelar: () => Promise<void>;
  exportar: () => Promise<void>;
}

const SIN_LEER = { leido: null, elegida: -1, pista: null } as const;
const NADA = {
  ...SIN_LEER,
  ocupado: null,
  trabajo: null,
  error: null,
  importado: null,
  exportado: null,
} as const;

export const usarMidi = create<Estado>()((poner, leer) => {
  /** Hace algo con un archivo, si no se está ya con otro. Lo de otra canción no se enseña. */
  const ocuparse = async (en: "leyendo" | "guardando", tarea: (vale: () => boolean) => Promise<void>) => {
    const { reproductor } = usarProyecto.getState();
    if (!reproductor || leer().ocupado) return;
    const vale = () => usarProyecto.getState().reproductor === reproductor;
    poner({ ...NADA, ocupado: en });
    try {
      await tarea(vale);
    } catch (fallo) {
      if (vale()) poner({ error: comoErrorApi(fallo) });
    } finally {
      poner({ ocupado: null });
    }
  };

  return {
    ...NADA,

    elegirArchivo: () =>
      ocuparse("leyendo", async (vale) => {
        const { job_id } = await llamar((api) => api.importar_midi());
        if (job_id === null) return;
        const final = await seguirTrabajo(job_id, (trabajo) => vale() && poner({ trabajo }));
        if (!vale()) return;
        poner({ error: final.error });
        if (final.estado !== "completado") return;
        const leido = final.resultado as MidiLeido;
        poner({ leido });
        await leer().elegirPista(leido.pistas.findIndex(({ notas, cabe }) => notas > 0 && cabe));
      }),

    elegirPista: async (elegida) => {
      const { leido } = leer();
      if (!leido) return;
      poner({ elegida, pista: null, error: null });
      if (elegida < 0) return;
      const sigue = () => leer().leido === leido && leer().elegida === elegida;
      try {
        const pista = await llamar((api) => api.leer_pista_midi(leido.id, elegida));
        if (sigue()) poner({ pista });
      } catch (fallo) {
        if (sigue()) poner({ ...SIN_LEER, error: comoErrorApi(fallo) });
      }
    },

    importar: (modo) => {
      const { leido, pista } = leer();
      const limites = leerLimites();
      if (!leido || !pista || !limites) return;
      const { nuevas, ...cambios } = encajar(pista, limites, usarProyecto.getState().semitonos);
      if (!nuevas.length) return;
      const antes = modo === "anadir" ? leerNotas() : [];
      const edicion = anadir(antes, nuevas);
      usarNotas.getState().aplicar(edicion);
      const pisadas = antes.length + nuevas.length - edicion.notas.length;
      poner({
        ...SIN_LEER,
        importado: { archivo: leido.nombre, notas: nuevas.length, cambios: { ...cambios, pisadas } },
      });
    },

    cerrar: () => poner(SIN_LEER),

    cancelar: async () => {
      const { trabajo, ocupado } = leer();
      if (!trabajo || !ocupado) return;
      try {
        await llamar((api) => api.cancelar_trabajo(trabajo.job_id));
      } catch (fallo) {
        poner({ error: comoErrorApi(fallo) });
      }
    },

    exportar: () =>
      ocuparse("guardando", async (vale) => {
        const { proyecto, titulo } = usarProyecto.getState();
        const nombre = titulo.trim() || proyecto!.cancion.nombre;
        const { destino } = await llamar((api) => api.elegir_destino_midi(nombre));
        const { proyecto: actual, semitonos } = usarProyecto.getState();
        if (!destino || !vale() || !actual) return;
        const exportado = await llamar((api) =>
          api.exportar_midi(nombre, actual.partitura, semitonos, destino.id),
        );
        if (vale()) poner({ exportado });
      }),
  };
});

/**
 * Las notas de la pista que caben en la canción y en el piano, listas para escribirlas.
 *
 * Las del archivo están como tienen que sonar, y se escriben en el tono original.
 */
export function encajar(
  { notas, ...delArchivo }: NotasMidi,
  { tick, midi }: Limites,
  semitonos: number,
): Omit<Cambios, "pisadas"> & { nuevas: Notas } {
  const dentro = (valor: number, [minimo, maximo]: readonly [number, number]) =>
    valor >= minimo && valor <= maximo;
  const escritas = notas.map((nota) => ({ ...nota, midi: nota.midi - semitonos }));
  const enLaCancion = escritas.filter((nota) => dentro(nota.tick, tick));
  const nuevas = enLaCancion.filter((nota) => dentro(nota.midi, midi));
  return {
    ...delArchivo,
    nuevas,
    fuera_de_la_cancion: escritas.length - enLaCancion.length,
    fuera_del_piano: enLaCancion.length - nuevas.length,
  };
}

usarProyecto.subscribe((ahora, antes) => {
  if (ahora.reproductor !== antes.reproductor) {
    const { ocupado } = usarMidi.getState();
    usarMidi.setState({ ...NADA, ocupado });
  } else if (ahora.proyecto?.partitura.notas !== antes.proyecto?.partitura.notas) {
    // Lo que se dice de lo importado ya no vale si se deshace o se sigue escribiendo.
    usarMidi.setState({ importado: null });
  }
});
