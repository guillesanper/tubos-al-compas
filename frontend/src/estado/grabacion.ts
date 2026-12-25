import { create } from "zustand";
import type { Reproductor } from "../audio/reproductor";
import type { Notas } from "../piano-roll/edicion";
import { BASE_INICIAL, BASE_MAXIMA, BASE_MINIMA, letrasDesde, notaDeTecla } from "../piano-roll/teclas";
import type { Nota, Pulso, Ritmo } from "../puente/contratos";
import { aSegundos, aTicks, ticksPorCompas, ticksPorPulso } from "../ritmo/cuentas";
import { usarEnsayo } from "./ensayo";
import { oirTambien, tocar } from "./escucha";
import { juntarToma, usarNotas } from "./notas";
import { usarProyecto } from "./proyecto";
import { leerPosicion, usarReproduccion } from "./reproduccion";

/** Segundos que se admite adelantarse a la primera nota, aunque la rejilla sea más fina. */
const ADELANTO = 0.1;

interface Estado {
  grabando: boolean;
  /** Lo que se ha tocado, con los ticks tal como han caído. Se ajusta al terminar. */
  toma: Notas;
  /** Nota MIDI, tal como suena, del Do de la izquierda. */
  base: number;
  /** Las que se están tocando, tal como suenan. */
  tocadas: ReadonlySet<number>;
  /** Segundos que se tarda en pulsar una tecla, aparte de la latencia. */
  retraso: number;
  /** Con un compás de cuenta atrás. */
  grabar: () => void;
  /** Escribe la toma y para la canción. */
  terminar: () => void;
  /** Dice si esa tecla es del piano. `marca` es la hora del evento. */
  pulsar: (codigo: string, marca: number) => boolean;
  soltar: (codigo: string, marca: number) => void;
  soltarTodas: () => void;
  /** Crea los sonidos de las teclas, para que la primera vez no se retrasen. */
  preparar: () => void;
  cambiarOctava: (octavas: number) => void;
  ponerRetraso: (retraso: number) => void;
}

const NADA: Notas = [];
const NINGUNA: ReadonlySet<number> = new Set();

/** Las teclas que siguen apretadas. La nota es nula si no se graba. */
const apretadas = new Map<string, { midi: number; marca: number; nota: Nota | null }>();
/** En el que se graba. Con otro, la toma ya no tiene sitio. */
let propio: Reproductor | null = null;

const leerRitmo = () => usarProyecto.getState().proyecto?.partitura.ritmo ?? null;

export const usarGrabacion = create<Estado>()((poner, leer) => {
  const marcarTocadas = () =>
    poner({ tocadas: new Set([...apretadas.values()].map(({ midi }) => midi)) });

  /** Nula si no se graba o si es de la cuenta atrás. */
  const anotar = (midi: number, marca: number): Nota | null => {
    const { reproductor, semitonos } = usarProyecto.getState();
    const ritmo = leerRitmo();
    const marcha = reproductor?.marcha;
    if (!leer().grabando || !reproductor || !ritmo || !marcha) return null;
    const { rejilla } = usarNotas.getState();
    const t = reproductor.instanteAl(
      marca,
      usarReproduccion.getState().ajustes.latencia + leer().retraso,
    );
    const media = aSegundos(ritmo, rejilla / 2) - ritmo.compas_1;
    if (marcha.desde - t > Math.max(ADELANTO, media)) return null;
    // Hasta que se suelte no se sabe cuánto dura.
    const nota = { tick: aTicks(ritmo, t), duracion: rejilla, midi: midi - semitonos };
    poner({ toma: [...leer().toma, nota] });
    return nota;
  };

  return {
    grabando: false,
    toma: NADA,
    base: BASE_INICIAL,
    tocadas: NINGUNA,
    retraso: 0,

    grabar: () => {
      const { reproductor } = usarProyecto.getState();
      const ritmo = leerRitmo();
      if (!reproductor || !ritmo || leer().grabando) return;
      const { trozo } = usarEnsayo.getState();
      const tick = trozo ? trozo.inicio : compasDePartida(ritmo);
      const inicio = aSegundos(ritmo, tick);
      // Lo que se repite no puede empezar antes que el audio.
      const desde = trozo ? Math.max(0, inicio) : inicio;
      usarReproduccion.getState().empezarEn(desde, contarAntes(ritmo, tick, desde));
      propio = reproductor;
      poner({ grabando: true, toma: NADA });
    },

    terminar: () => {
      if (!leer().grabando) return;
      leer().soltarTodas();
      const { toma } = leer();
      poner({ grabando: false, toma: NADA });
      if (usarProyecto.getState().reproductor !== propio) return;
      usarReproduccion.getState().pausar();
      usarNotas.getState().escribirToma(toma, usarEnsayo.getState().trozo);
    },

    pulsar: (codigo, marca) => {
      const midi = notaDeTecla(codigo, leer().base);
      if (midi === undefined) return false;
      if (apretadas.has(codigo)) return true;
      tocar(midi, false);
      apretadas.set(codigo, { midi, marca, nota: anotar(midi, marca) });
      marcarTocadas();
      return true;
    },

    soltar: (codigo, marca) => {
      const tecla = apretadas.get(codigo);
      if (!tecla) return;
      apretadas.delete(codigo);
      marcarTocadas();
      const ritmo = leerRitmo();
      const { reproductor } = usarProyecto.getState();
      const { toma, grabando } = leer();
      if (!grabando || !ritmo || !tecla.nota || reproductor !== propio) return;
      // Por el reloj: si se repite un trozo, se puede soltar ya en la vuelta siguiente.
      const segundos = ((marca - tecla.marca) / 1000) * (reproductor?.marcha?.velocidad ?? 1);
      const duracion = Math.max(1, aTicks(ritmo, ritmo.compas_1 + segundos));
      poner({ toma: toma.map((nota) => (nota === tecla.nota ? { ...nota, duracion } : nota)) });
    },

    soltarTodas: () => {
      for (const codigo of [...apretadas.keys()]) leer().soltar(codigo, performance.now());
    },

    preparar: () => {
      usarProyecto.getState().reproductor?.preparar(letrasDesde(leer().base).keys());
    },

    cambiarOctava: (octavas) => {
      const base = leer().base + 12 * octavas;
      if (base < BASE_MINIMA || base > BASE_MAXIMA) return;
      poner({ base });
      leer().preparar();
    },
    ponerRetraso: (retraso) => poner({ retraso }),
  };
});

/** El principio del compás por el que se va o, si la canción está detenida, el del 1. */
function compasDePartida(ritmo: Ritmo): number {
  const t = leerPosicion();
  const { escena } = usarProyecto.getState();
  if (usarReproduccion.getState().marcha === "detenida" || !escena || t >= escena.duracion) return 0;
  const compas = ticksPorCompas(ritmo);
  // La pausa puede haber quedado un pelo antes de la línea.
  return Math.floor(aTicks(ritmo, Math.max(0, t)) / compas + 1e-3) * compas + 0;
}

/** Los pulsos del compás anterior, y los que falten hasta `desde`. */
function contarAntes(ritmo: Ritmo, tick: number, desde: number): Pulso[] {
  const [compas, pulso] = [ticksPorCompas(ritmo), ticksPorPulso(ritmo)];
  const pulsos: Pulso[] = [];
  for (let i = 0; ; i++) {
    const t = aSegundos(ritmo, tick - compas + i * pulso);
    if (t > desde - 1e-3) return pulsos;
    pulsos.push({ t, numero: (i % (compas / pulso)) + 1 });
  }
}

/** Las notas escritas y las de la toma: es lo que habría si se terminara ahora. */
export function leerNotasConToma(): Notas {
  return juntarToma(usarGrabacion.getState().toma, usarEnsayo.getState().trozo).notas;
}

usarReproduccion.subscribe((ahora, antes) => {
  // Al pausar, al detener y al llegar al final.
  if (antes.marcha === "en_marcha" && ahora.marcha !== "en_marcha") {
    usarGrabacion.getState().terminar();
  }
});
usarProyecto.subscribe((ahora, antes) => {
  if (ahora.reproductor === antes.reproductor) return;
  propio = null;
  usarGrabacion.setState({ grabando: false, toma: NADA });
});
usarGrabacion.subscribe((ahora, antes) => {
  if (ahora.toma !== antes.toma) oirTambien(usarEnsayo.getState().trozo ? ahora.toma : NADA);
});
