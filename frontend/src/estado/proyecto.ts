import { create } from "zustand";
import { abrirAudio, leerAudio, leerOnda } from "../audio/abrir";
import type { Reproductor } from "../audio/reproductor";
import type { ImagenDeFondo } from "../motor-animacion/imagen";
import type {
  ApiPuente,
  ErrorApi,
  Escena,
  ImagenFondo,
  Partitura,
  Proyecto,
  ProyectoAbierto,
  Respuesta,
  Trabajo,
} from "../puente/contratos";
import { leerImagen } from "../puente/imagen";
import { comoErrorApi, llamar, seguirTrabajo } from "../puente/puente";
import type { DatosOnda } from "../ritmo/onda";
import {
  type AspectoTubo,
  type AspectoTubos,
  leerAspecto,
  LOS_OCHO,
  mismosTubos,
  personalizar,
} from "./tubos";

/** De dónde ha salido lo que está abierto. Es otro objeto cada vez que se abre algo. */
export interface Apertura {
  /** Nulo si es una canción o la demostración. */
  guardado: ProyectoAbierto | null;
  /** Viene de la copia automática: está sin guardar. */
  recuperado: boolean;
}

/** La imagen de fondo elegida, con lo que se dice de ella. */
export type ImagenElegida = ImagenDeFondo & Pick<ImagenFondo, "nombre" | "animada">;

interface Estado {
  apertura: Apertura;
  /** Lo que está abierto. Se conserva si lo siguiente falla o se cancela. */
  proyecto: Proyecto | null;
  /** La del proyecto, con el título, los nombres y los colores elegidos. Es la que se dibuja. */
  escena: Escena | null;
  reproductor: Reproductor | null;
  onda: DatosOnda | null;
  titulo: string;
  /** Es de la canción: al abrir otra no se conserva. Se elige en `estado/imagen.ts`. */
  imagen: ImagenElegida | null;
  /** Es del aula, no de la canción: se conserva al abrir otra. */
  aspecto: AspectoTubos;
  /** Notas MIDI de los tubos que hay, de grave a agudo. También son del aula. */
  tubos: readonly number[];
  /** Desde que se pide hasta que la canción se puede oír. */
  abriendo: boolean;
  /** El que prepara la canción. Es nulo mientras se elige el archivo. */
  trabajo: Trabajo | null;
  error: ErrorApi | null;
  /** Algo del proyecto que no se ha podido abrir, aunque lo demás esté bien. */
  aviso: ErrorApi | null;
  elegirCancion: () => Promise<boolean>;
  abrirDemostracion: () => Promise<boolean>;
  /** Todas devuelven si se ha llegado a abrir. */
  abrirProyecto: () => Promise<boolean>;
  recuperarCopia: () => Promise<boolean>;
  /** Cierra lo que haya abierto y empieza de cero. */
  vaciar: () => void;
  cancelar: () => Promise<void>;
  cambiarTitulo: (titulo: string) => void;
  ponerImagen: (imagen: ImagenElegida | null) => void;
  /** Lo transportado que está el audio que se oye. Las notas se ven en ese tono. */
  semitonos: number;
  /** Cambia el ritmo o las notas. */
  cambiarPartitura: (cambios: Partial<Partitura>) => void;
  ponerTono: (semitonos: number) => void;
  cambiarTubo: (midi: number, cambios: Partial<AspectoTubo>) => void;
  /** Vuelve a los nombres y colores de partida. No cambia qué tubos hay. */
  restaurarTubos: () => void;
  /** Tiene que quedar alguno. */
  ponerTubos: (tubos: readonly number[]) => void;
}

const NADA = {
  proyecto: null,
  escena: null,
  reproductor: null,
  onda: null,
  titulo: "",
  imagen: null,
  aviso: null,
  semitonos: 0,
} as const;

type Pedir = (api: ApiPuente) => Promise<Respuesta<{ job_id: string | null }>>;

let peticion = 0;
let alDia: Promise<boolean> = Promise.resolve(true);

/** Espera a que la escena tenga los últimos cambios. Es falso si no se ha podido. */
export const escenaAlDia = (): Promise<boolean> => alDia;

export const usarProyecto = create<Estado>()((poner, leer) => {
  const cambiarLoAbierto = (nuevo: Partial<Estado>) => {
    const anterior = leer().reproductor;
    peticion++;
    alDia = Promise.resolve(true);
    poner(nuevo);
    anterior?.cerrar().catch(console.error);
  };

  const abrir = async (pedir: Pedir, recuperado = false): Promise<boolean> => {
    if (leer().abriendo) return false;
    poner({ abriendo: true, trabajo: null, error: null });
    try {
      const { job_id } = await llamar(pedir);
      if (job_id === null) return false;
      const final = await seguirTrabajo(job_id, (trabajo) => poner({ trabajo }));
      if (final.estado !== "completado") {
        poner({ error: final.error });
        return false;
      }
      const resultado = final.resultado as Proyecto | ProyectoAbierto;
      const guardado = "contenido" in resultado ? resultado : null;
      const proyecto = "contenido" in resultado ? resultado.proyecto : resultado;
      const onda = await leerOnda(proyecto.onda);
      const { imagen, aviso } = await abrirImagen(guardado);
      const reproductor = await abrirAudio(proyecto.cancion.audio);
      if (guardado) await ponerTransporte(reproductor, guardado);
      // Con lo guardado vuelven sus tubos. Una canción nueva usa los que haya.
      const aspecto = guardado ? leerAspecto(guardado.contenido.tubos) : leer().aspecto;
      const tubos = guardado ? guardado.contenido.instrumento.tubos : leer().tubos;
      const { titulo } = proyecto.escena;
      const tono = guardado?.contenido.tono;
      cambiarLoAbierto({
        apertura: { guardado, recuperado },
        proyecto,
        reproductor,
        onda,
        titulo,
        imagen,
        aviso,
        aspecto,
        tubos,
        escena: componer(proyecto, titulo, aspecto),
        semitonos: tono?.se_oye ? tono.semitonos : 0,
      });
      // Una canción nueva viene siempre con los ocho de partida.
      if (!guardado && !mismosTubos(tubos, LOS_OCHO)) alDia = recomponer();
      return true;
    } catch (fallo) {
      poner({ error: comoErrorApi(fallo) });
      return false;
    } finally {
      poner({ abriendo: false });
    }
  };

  /** Pide a Python la escena de lo que hay ahora. Dice si ha quedado al día. */
  const recomponer = async (): Promise<boolean> => {
    const { proyecto, semitonos, tubos } = leer();
    if (!proyecto) return true;
    const propia = ++peticion;
    const { titulo, duracion } = proyecto.escena;
    try {
      const escena = await llamar((api) =>
        api.componer_escena(titulo, duracion, proyecto.partitura, semitonos, { tubos: [...tubos] }),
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
    ...NADA,
    apertura: { guardado: null, recuperado: false },
    aspecto: {},
    tubos: LOS_OCHO,
    abriendo: false,
    trabajo: null,
    error: null,

    elegirCancion: () => abrir((api) => api.importar_cancion()),
    abrirDemostracion: () => abrir((api) => api.preparar_demostracion()),
    abrirProyecto: () => abrir((api) => api.abrir_proyecto()),
    recuperarCopia: () => abrir((api) => api.recuperar_copia(), true),
    vaciar: () => {
      if (leer().abriendo) return;
      const apertura = { guardado: null, recuperado: false };
      cambiarLoAbierto({ ...NADA, apertura, trabajo: null, error: null });
    },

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
    ponerImagen: (imagen) => poner({ imagen, aviso: null }),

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
    ponerTubos: (elegidos) => {
      const tubos = elegidos.toSorted((a, b) => a - b);
      if (!tubos.length || mismosTubos(tubos, leer().tubos)) return;
      poner({ tubos, error: null });
      alDia = recomponer();
    },
  };
});

function componer({ escena }: Proyecto, titulo: string, aspecto: AspectoTubos): Escena {
  return { ...personalizar(escena, aspecto), titulo: titulo.trim() };
}

/** La imagen que se guardó. Si no se puede, se abre lo demás y se avisa. */
async function abrirImagen(
  guardado: ProyectoAbierto | null,
): Promise<Pick<Estado, "imagen" | "aviso">> {
  if (!guardado?.imagen) return { imagen: null, aviso: guardado?.aviso ?? null };
  const { direccion, ...datos } = guardado.imagen;
  try {
    const velo = guardado.contenido.imagen!.velo;
    return { imagen: { ...datos, mapa: await leerImagen(direccion), velo }, aviso: null };
  } catch (fallo) {
    return { imagen: null, aviso: comoErrorApi(fallo) };
  }
}

async function ponerTransporte(reproductor: Reproductor, { transporte, contenido }: ProyectoAbierto) {
  if (!transporte) return;
  try {
    reproductor.ponerTransportada(await leerAudio(reproductor.contexto, transporte.audio));
  } catch (fallo) {
    await reproductor.cerrar();
    throw fallo;
  }
  if (!contenido.tono?.se_oye) reproductor.escuchar("original");
}
