import { create } from "zustand";
import { abrirAudio, leerOnda } from "../audio/abrir";
import type { Reproductor } from "../audio/reproductor";
import type { ApiPuente, ErrorApi, Escena, Proyecto, Respuesta, Ritmo, Trabajo } from "../puente/contratos";
import { comoErrorApi, llamar, seguirTrabajo } from "../puente/puente";
import type { DatosOnda } from "../ritmo/onda";
import { type AspectoTubo, type AspectoTubos, personalizar } from "./tubos";

interface Estado {
  /** Lo que está abierto. Se conserva si lo siguiente falla o se cancela. */
  proyecto: Proyecto | null;
  /** La del proyecto, con el título, los nombres y los colores elegidos. Es la que se dibuja. */
  escena: Escena | null;
  reproductor: Reproductor | null;
  onda: DatosOnda | null;
  titulo: string;
  /** Es del aula, no de la canción: se conserva al abrir otra. */
  aspecto: AspectoTubos;
  /** Desde que se pide hasta que la canción se puede oír. */
  abriendo: boolean;
  /** El que prepara la canción. Es nulo mientras se elige el archivo. */
  trabajo: Trabajo | null;
  error: ErrorApi | null;
  elegirCancion: () => Promise<void>;
  abrirDemostracion: () => Promise<void>;
  cancelar: () => Promise<void>;
  cambiarTitulo: (titulo: string) => void;
  /** Termina cuando la escena ya lo tiene. */
  ponerRitmo: (ritmo: Ritmo) => Promise<void>;
  cambiarTubo: (midi: number, cambios: Partial<AspectoTubo>) => void;
  restaurarTubos: () => void;
}

type Pedir = (api: ApiPuente) => Promise<Respuesta<{ job_id: string | null }>>;

export const usarProyecto = create<Estado>()((poner, leer) => {
  const abrir = async (pedir: Pedir) => {
    if (leer().abriendo) return;
    poner({ abriendo: true, trabajo: null, error: null });
    try {
      const { job_id } = await llamar(pedir);
      if (job_id === null) return;
      const final = await seguirTrabajo(job_id, (trabajo) => poner({ trabajo }));
      if (final.estado !== "completado") return poner({ error: final.error });
      const proyecto = final.resultado as Proyecto;
      const onda = await leerOnda(proyecto.onda);
      const reproductor = await abrirAudio(proyecto.cancion.audio);
      const anterior = leer().reproductor;
      const { titulo } = proyecto.escena;
      const escena = componer(proyecto, titulo, leer().aspecto);
      poner({ proyecto, reproductor, onda, titulo, escena });
      anterior?.cerrar().catch(console.error);
    } catch (fallo) {
      poner({ error: comoErrorApi(fallo) });
    } finally {
      poner({ abriendo: false });
    }
  };

  const cambiar = (cambios: Partial<Pick<Estado, "titulo" | "aspecto">>) => {
    const { proyecto, titulo, aspecto } = { ...leer(), ...cambios };
    poner({ ...cambios, escena: proyecto && componer(proyecto, titulo, aspecto) });
  };

  return {
    proyecto: null,
    escena: null,
    reproductor: null,
    onda: null,
    titulo: "",
    aspecto: {},
    abriendo: false,
    trabajo: null,
    error: null,

    elegirCancion: () => abrir((api) => api.importar_cancion()),
    abrirDemostracion: () => abrir((api) => api.preparar_demostracion()),

    cancelar: async () => {
      const { trabajo, abriendo } = leer();
      if (!trabajo || !abriendo) return;
      try {
        await llamar((api) => api.cancelar_trabajo(trabajo.job_id));
      } catch (fallo) {
        poner({ error: comoErrorApi(fallo) });
      }
    },

    cambiarTitulo: (titulo) => cambiar({ titulo }),

    ponerRitmo: async (ritmo) => {
      const { proyecto } = leer();
      if (!proyecto) return;
      const partitura = { ...proyecto.partitura, ritmo };
      poner({ proyecto: { ...proyecto, partitura }, error: null });
      try {
        const { titulo, duracion } = proyecto.escena;
        const escena = await llamar((api) => api.componer_escena(titulo, duracion, partitura));
        // Si ya hay otro ritmo u otra canción, su escena viene detrás.
        const actual = leer().proyecto;
        if (actual?.partitura !== partitura) return;
        const compuesto = { ...actual, escena };
        poner({ proyecto: compuesto, escena: componer(compuesto, leer().titulo, leer().aspecto) });
      } catch (fallo) {
        poner({ error: comoErrorApi(fallo) });
      }
    },
    cambiarTubo: (midi, cambios) => {
      const { aspecto } = leer();
      cambiar({ aspecto: { ...aspecto, [midi]: { ...aspecto[midi], ...cambios } } });
    },
    restaurarTubos: () => cambiar({ aspecto: {} }),
  };
});

function componer({ escena }: Proyecto, titulo: string, aspecto: AspectoTubos): Escena {
  return { ...personalizar(escena, aspecto), titulo: titulo.trim() };
}
