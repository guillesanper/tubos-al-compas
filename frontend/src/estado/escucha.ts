import { create } from "zustand";
import type { NotaSonora } from "../audio/instrumento";
import type { Nota } from "../puente/contratos";
import { aSegundos } from "../ritmo/cuentas";
import { usarProyecto } from "./proyecto";

export const ESCUCHAS = [
  { oir: "cancion", nombre: "Solo la canción" },
  { oir: "notas", nombre: "Solo las notas" },
  { oir: "las_dos", nombre: "Las dos" },
] as const;

export type Oir = (typeof ESCUCHAS)[number]["oir"];

interface Estado {
  /** Qué suena al reproducir. El vídeo lleva siempre la canción. */
  oir: Oir;
  /** De 0 a 1. */
  volumenes: { cancion: number; notas: number };
  elegir: (oir: Oir) => void;
  ponerVolumen: (de: "cancion" | "notas", volumen: number) => void;
}

export const usarEscucha = create<Estado>()((poner, leer) => ({
  oir: "las_dos",
  volumenes: { cancion: 1, notas: 0.6 },
  elegir: (oir) => poner({ oir }),
  ponerVolumen: (de, volumen) => poner({ volumenes: { ...leer().volumenes, [de]: volumen } }),
}));

/** Hace sonar una nota. `midi` es tal como suena. Con `sola`, corta la que se tocó antes. */
export function tocar(midi: number, sola = true): void {
  usarProyecto.getState().reproductor?.tocar(midi, sola);
}

/** Lo que se está grabando mientras se repite un trozo: se oye en la vuelta siguiente. */
let deLaToma: readonly Nota[] = [];

export function oirTambien(toma: readonly Nota[]): void {
  if (toma === deLaToma) return;
  deLaToma = toma;
  ponerNotas();
}

/** Las notas escritas, también las que no tienen tubo, en el tono que se oye. */
function leerNotasSonoras(): NotaSonora[] {
  const { proyecto, escena, semitonos } = usarProyecto.getState();
  const ritmo = proyecto?.partitura.ritmo;
  if (!ritmo || !escena) return [];
  return [...proyecto.partitura.notas, ...deLaToma]
    .map(({ tick, duracion, midi }) => {
      const t = aSegundos(ritmo, tick);
      return { t, duracion: aSegundos(ritmo, tick + duracion) - t, midi: midi + semitonos };
    })
    .filter(({ t }) => t >= 0 && t < escena.duracion);
}

function ponerNotas() {
  const { oir } = usarEscucha.getState();
  usarProyecto.getState().reproductor?.ponerNotas(oir === "cancion" ? [] : leerNotasSonoras());
}

function ponerVolumenes() {
  const { oir, volumenes } = usarEscucha.getState();
  const { reproductor } = usarProyecto.getState();
  reproductor?.ponerVolumen("cancion", oir === "notas" ? 0 : volumenes.cancion);
  reproductor?.ponerVolumen("notas", volumenes.notas);
}

usarEscucha.subscribe((ahora, antes) => {
  ponerVolumenes();
  if (ahora.oir !== antes.oir) ponerNotas();
});

usarProyecto.subscribe((ahora, antes) => {
  const otra = ahora.reproductor !== antes.reproductor;
  // Con «Solo las notas», una canción recién abierta no sonaría.
  if (otra) usarEscucha.setState({ oir: "las_dos" });
  if (
    otra ||
    ahora.proyecto?.partitura !== antes.proyecto?.partitura ||
    ahora.semitonos !== antes.semitonos
  ) {
    ponerNotas();
  }
});
