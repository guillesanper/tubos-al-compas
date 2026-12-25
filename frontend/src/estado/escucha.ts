import { create } from "zustand";
import type { NotaSonora } from "../audio/instrumento";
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
  elegir: (oir: Oir) => void;
}

export const usarEscucha = create<Estado>()((poner) => ({
  oir: "las_dos",
  elegir: (oir) => poner({ oir }),
}));

/** Las notas escritas, también las que no tienen tubo, en el tono que se oye. */
function leerNotasSonoras(): NotaSonora[] {
  const { proyecto, escena, semitonos } = usarProyecto.getState();
  const ritmo = proyecto?.partitura.ritmo;
  if (!ritmo || !escena) return [];
  return proyecto.partitura.notas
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

usarEscucha.subscribe((ahora, antes) => {
  if (ahora.oir === antes.oir) return;
  usarProyecto.getState().reproductor?.oirCancion(ahora.oir !== "notas");
  ponerNotas();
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
