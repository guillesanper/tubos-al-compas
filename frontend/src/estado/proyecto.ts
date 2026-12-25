import { create } from "zustand";
import { abrirAudio, leerOnda } from "../audio/abrir";
import type { Reproductor } from "../audio/reproductor";
import type { ApiPuente, ErrorApi, Escena, Partitura, Proyecto, Respuesta, Trabajo } from "../puente/contratos";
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
  /** Lo transportado que está el audio que se oye. Las notas se ven en ese tono. */
  semitonos: number;
  /** Cambia el ritmo o las notas. */
  cambiarPartitura: (cambios: Partial<Partitura>) => void;
  ponerTono: (semitonos: number) => void;
  cambiarTubo: (midi: number, cambios: Partial<AspectoTubo>) => void;
  restaurarTubos: () => void;
}

type Pedir = (api: ApiPuente) => Promise<Respuesta<{ job_id: string | null }>>;

let peticion = 0;
let alDia: Promise<boolean> = Promise.resolve(true);

/** Espera a que la escena tenga los últimos cambios. Es falso si no se ha podido. */
export const escenaAlDia = (): Promise<boolean> => alDia;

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
      peticion++;
      alDia = Promise.resolve(true);
      poner({ proyecto, reproductor, onda, titulo, escena, semitonos: 0 });
      anterior?.cerrar().catch(console.error);
    } catch (fallo) {
      poner({ error: comoErrorApi(fallo) });
    } finally {
      poner({ abriendo: false });
    }
  };

  /** Pide a Python la escena de lo que hay ahora. Dice si ha quedado al día. */
  const recomponer = async (): Promise<boolean> => {
    const { proyecto, semitonos } = leer();
    if (!proyecto) return true;
    const propia = ++peticion;
    const { titulo, duracion } = proyecto.escena;
    try {
      const escena = await llamar((api) =>
        api.componer_escena(titulo, duracion, proyecto.partitura, semitonos),
      );
      // Si ya hay otro cambio u otra canción, su escena viene detrás.
      if (propia !== peticion) return alDia;
      const compuesto = { ...leer().proyecto!, escena };
      poner({ proyecto: compuesto, escena: componer(compuesto, leer().titulo, leer().aspecto) });
      return true;
    } catch (fallo) {
      if (propia !== peticion) return alDia;
      poner({ error: comoErrorApi(fallo) });
      return false;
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
    semitonos: 0,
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

    cambiarPartitura: (cambios) => {
      const { proyecto } = leer();
      if (!proyecto) return;
      const partitura = { ...proyecto.partitura, ...cambios };
      poner({ proyecto: { ...proyecto, partitura }, error: null });
      alDia = recomponer();
    },
    ponerTono: (semitonos) => {
      if (semitonos === leer().semitonos) return;
      poner({ semitonos });
      alDia = recomponer();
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
