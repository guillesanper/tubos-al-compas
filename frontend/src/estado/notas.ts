import { create } from "zustand";
import {
  alargar,
  anadir,
  borrar,
  type Edicion,
  final,
  type Limites,
  mover,
  type Notas,
  pegar,
  type Seleccion,
} from "../piano-roll/edicion";
import { limitesDe, MIDI_MAXIMO, MIDI_MINIMO } from "../piano-roll/geometria";
import { DURACION_LIBRE } from "../piano-roll/gestos";
import type { Celda } from "../piano-roll/dibujar";
import type { Nota, Tubo } from "../puente/contratos";
import { usarProyecto } from "./proyecto";

/** A qué se ajustan las notas, en ticks. */
export const REJILLAS = [
  { ticks: 480, nombre: "Negra" },
  { ticks: 240, nombre: "Corchea" },
  { ticks: 120, nombre: "Semicorchea" },
  { ticks: 160, nombre: "Tresillo de corchea" },
  { ticks: 1, nombre: "Libre" },
] as const;

/** En «Libre» las flechas avanzan esto. */
const PASO_LIBRE = 10;

interface Estado {
  seleccion: Seleccion;
  pasado: readonly Notas[];
  futuro: readonly Notas[];
  portapapeles: Notas;
  rejilla: number;
  /** Dónde se escribe con el teclado y dónde se pega. */
  celda: Celda;
  ponerRejilla: (rejilla: number) => void;
  ponerCelda: (celda: Celda) => void;
  /** La lleva a la línea siguiente de la rejilla o a la anterior. */
  moverCelda: (pasos: number) => void;
  elegir: (notas: Iterable<Nota>) => void;
  elegirTodo: () => void;
  /** Guarda un cambio terminado. Es un solo paso al deshacer. */
  aplicar: (edicion: Edicion) => void;
  /** Escribe una nota tal como suena. */
  escribir: (tick: number, midi: number) => void;
  mover: (pasos: number, semitonos: number) => void;
  alargar: (pasos: number) => void;
  borrar: () => void;
  copiar: () => void;
  pegar: () => void;
  /** Repite la selección justo detrás de ella. */
  duplicar: () => void;
  deshacer: () => void;
  rehacer: () => void;
}

const VACIO: Notas = [];
const NINGUNA: Seleccion = new Set();
const INICIAL = {
  seleccion: NINGUNA,
  pasado: [] as readonly Notas[],
  futuro: [] as readonly Notas[],
  celda: { tick: 0, midi: 60 },
};

export const leerNotas = (): Notas => usarProyecto.getState().proyecto?.partitura.notas ?? VACIO;

/** Nulos si no hay ritmo: entonces no se puede escribir. */
function leerLimites(): Limites | null {
  const { proyecto, escena, semitonos } = usarProyecto.getState();
  const ritmo = proyecto?.partitura.ritmo;
  return ritmo && escena ? limitesDe({ ritmo, duracion: escena.duracion, semitonos }) : null;
}

export const usarNotas = create<Estado>()((poner, leer) => {
  const editar = (): Edicion => ({ notas: leerNotas(), seleccion: leer().seleccion });
  const paso = () => (leer().rejilla === 1 ? PASO_LIBRE : leer().rejilla);
  const volver = (de: "pasado" | "futuro", a: "pasado" | "futuro") => {
    const lista = leer()[de];
    const notas = lista.at(-1);
    if (!notas) return;
    poner({ [de]: lista.slice(0, -1), [a]: [...leer()[a], leerNotas()], seleccion: NINGUNA });
    usarProyecto.getState().cambiarPartitura({ notas: [...notas] });
  };
  const ponerCopia = (bloque: Notas, tick: number) => {
    if (!bloque.length) return;
    const limites = leerLimites();
    if (!limites) return;
    const edicion = pegar(leerNotas(), bloque, tick, limites);
    if (!edicion.seleccion.size) return;
    leer().aplicar(edicion);
    // La siguiente va detrás.
    const largo = final(bloque) - Math.min(...bloque.map((nota) => nota.tick));
    poner({ celda: { ...leer().celda, tick: ajustar(tick + largo, leer().rejilla, Math.ceil) } });
  };

  return {
    ...INICIAL,
    portapapeles: VACIO,
    rejilla: REJILLAS[0].ticks,

    ponerRejilla: (rejilla) => {
      const { celda } = leer();
      poner({ rejilla, celda: { ...celda, tick: ajustar(celda.tick, rejilla) } });
    },
    ponerCelda: ({ tick, midi }) => {
      const limites = leerLimites();
      if (!limites) return;
      const [primero, ultimo] = limites.tick;
      poner({
        celda: {
          tick: Math.min(ultimo, Math.max(primero, tick)),
          midi: Math.min(MIDI_MAXIMO, Math.max(MIDI_MINIMO, midi)),
        },
      });
    },
    moverCelda: (pasos) => {
      const { celda, rejilla } = leer();
      // Desde fuera de la rejilla, el primer paso solo llega a la línea más cercana.
      const linea = celda.tick / paso();
      const siguiente = pasos > 0 ? Math.floor(linea) + pasos : Math.ceil(linea) + pasos;
      const tick = rejilla === 1 ? celda.tick + pasos * paso() : siguiente * paso();
      leer().ponerCelda({ ...celda, tick });
    },
    elegir: (notas) => poner({ seleccion: new Set(notas) }),
    elegirTodo: () => poner({ seleccion: new Set(leerNotas()) }),

    aplicar: ({ notas, seleccion }) => {
      const anteriores = leerNotas();
      poner({ seleccion });
      if (notas === anteriores) return;
      poner({ pasado: [...leer().pasado, anteriores], futuro: [] });
      usarProyecto.getState().cambiarPartitura({ notas: [...notas] });
    },

    escribir: (tick, midi) => {
      const { rejilla } = leer();
      const limites = leerLimites();
      if (!limites || tick < limites.tick[0] || tick > limites.tick[1]) return;
      const duracion = rejilla === 1 ? DURACION_LIBRE : rejilla;
      const nota = { tick, duracion, midi: midi - usarProyecto.getState().semitonos };
      leer().aplicar({ ...anadir(leerNotas(), [nota]), seleccion: NINGUNA });
    },

    mover: (pasos, semitonos) => {
      const limites = leerLimites();
      if (limites) leer().aplicar(mover(editar(), pasos * paso(), semitonos, limites));
    },
    alargar: (pasos) => leer().aplicar(alargar(editar(), pasos * paso(), paso())),
    borrar: () => {
      if (leer().seleccion.size) leer().aplicar(borrar(editar()));
    },
    copiar: () => {
      if (leer().seleccion.size) poner({ portapapeles: [...leer().seleccion] });
    },
    pegar: () => ponerCopia(leer().portapapeles, leer().celda.tick),
    duplicar: () => {
      const { seleccion, rejilla } = leer();
      if (seleccion.size) ponerCopia([...seleccion], ajustar(final(seleccion), rejilla, Math.ceil));
    },
    deshacer: () => volver("pasado", "futuro"),
    rehacer: () => volver("futuro", "pasado"),
  };
});

/** El múltiplo de la rejilla que toca. */
function ajustar(tick: number, rejilla: number, redondear = Math.round): number {
  // Sumar 0 evita el −0.
  return redondear(tick / rejilla) * rejilla + 0;
}

/** Cuántas notas no tienen tubo en el tono que se oye. */
export function contarSinTubo(notas: Notas, tubos: readonly Tubo[], semitonos: number): number {
  const alturas = new Set(tubos.map(({ midi }) => midi));
  return notas.filter(({ midi }) => !alturas.has(midi + semitonos)).length;
}

/** Cuántas de las notas de ahora se quedan fuera del vídeo. */
export function usarSinTubo(): number {
  return usarProyecto(({ proyecto, escena, semitonos }) =>
    proyecto && escena ? contarSinTubo(proyecto.partitura.notas, escena.tubos, semitonos) : 0,
  );
}

export function avisarSinTubo(cuantas: number): string {
  return cuantas === 1
    ? "Hay 1 nota sin tubo. No sale en el vídeo."
    : `Hay ${cuantas} notas sin tubo. No salen en el vídeo.`;
}

usarProyecto.subscribe((ahora, antes) => {
  if (ahora.reproductor !== antes.reproductor) usarNotas.setState(INICIAL);
});
