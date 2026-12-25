import { create } from "zustand";
import { abrirAudio } from "../audio/abrir";
import type { Reproductor } from "../audio/reproductor";
import type { ApiPuente, ErrorApi, Escena, Proyecto, Respuesta, Trabajo } from "../puente/contratos";
import { comoErrorApi, llamar, seguirTrabajo } from "../puente/puente";
import { type AspectoTubo, type AspectoTubos, personalizar } from "./tubos";

interface Estado {
  /** Lo que está abierto. Se conserva si lo siguiente falla o se cancela. */
  proyecto: Proyecto | null;
  /** La del proyecto, con el título, los nombres y los colores elegidos. Es la que se dibuja. */
  escena: Escena | null;
  reproductor: Reproductor | null;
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
      const reproductor = await abrirAudio(proyecto.cancion.audio);
      const anterior = leer().reproductor;
      const { titulo } = proyecto.escena;
      poner({ proyecto, reproductor, titulo, escena: componer(proyecto, titulo, leer().aspecto) });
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
