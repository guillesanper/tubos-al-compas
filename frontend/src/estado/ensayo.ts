import { create } from "zustand";
import { leerAudio } from "../audio/abrir";
import type { Reproductor } from "../audio/reproductor";
import type { Trozo } from "../piano-roll/geometria";
import type { AudioLento, ErrorApi, Trabajo } from "../puente/contratos";
import { comoErrorApi, llamar, seguirTrabajo } from "../puente/puente";
import { aSegundos, ticksPorCompas } from "../ritmo/cuentas";
import { usarNotas } from "./notas";
import { usarProyecto } from "./proyecto";
import { usarTransporte } from "./transporte";

/** En tanto por ciento. */
export const VELOCIDADES = [100, 75, 50] as const;
export type Velocidad = (typeof VELOCIDADES)[number];

/** Lo que ayuda a sacar las notas de oído. Nada de esto cambia el vídeo. */
interface Estado {
  velocidad: Velocidad;
  /** Mientras se prepara la versión lenta se sigue oyendo la normal. */
  preparando: boolean;
  trabajo: Trabajo | null;
  error: ErrorApi | null;
  /** En ticks, para que siga en su compás si se corrige el ritmo. */
  trozo: Trozo | null;
  elegirVelocidad: (velocidad: Velocidad) => void;
  ponerTrozo: (trozo: Trozo | null) => void;
  /** Repite las notas elegidas o el compás del recuadro, y si ya se repite algo, lo deja. */
  alternarTrozo: () => void;
  /** Alarga lo que se repite hasta el compás del recuadro. */
  extenderTrozo: () => void;
}

const INICIAL = {
  velocidad: 100,
  preparando: false,
  trabajo: null,
  error: null,
  trozo: null,
} as const;

/** Cada cambio invalida la versión lenta que se estuviera preparando. */
let peticion = 0;

export const usarEnsayo = create<Estado>()((poner, leer) => ({
  ...INICIAL,

  elegirVelocidad: (velocidad) => {
    if (velocidad === leer().velocidad) return;
    poner({ velocidad });
    void preparar();
  },

  ponerTrozo: (trozo) => {
    poner({ trozo });
    aplicarTrozo();
  },

  alternarTrozo: () => leer().ponerTrozo(leer().trozo ? null : proponerTrozo()),

  extenderTrozo: () => {
    const [antes, compas] = [leer().trozo, compasDelRecuadro()];
    if (!antes || !compas) return leer().ponerTrozo(compas);
    leer().ponerTrozo({
      inicio: Math.min(antes.inicio, compas.inicio),
      fin: Math.max(antes.fin, compas.fin),
    });
  },
}));

async function preparar(): Promise<void> {
  const propia = ++peticion;
  const vigente = () => propia === peticion;
  const { velocidad, trabajo } = usarEnsayo.getState();
  const { proyecto, reproductor } = usarProyecto.getState();
  if (trabajo) llamar((api) => api.cancelar_trabajo(trabajo.job_id)).catch(console.error);
  reproductor?.ponerLento(null);
  usarEnsayo.setState({ preparando: velocidad !== 100, trabajo: null, error: null });
  if (!proyecto || !reproductor || velocidad === 100) return;

  const { version, resultado, variante } = usarTransporte.getState();
  const elegida = version === "transportada" ? resultado : null;
  const calidad = elegida?.variante ?? variante;
  try {
    const { job_id } = await llamar((api) =>
      api.ralentizar_cancion(
        proyecto.cancion.audio,
        elegida?.semitonos ?? 0,
        // La calidad rápida adelanta los golpes al ir más despacio.
        calidad === "r2" ? "r3" : calidad,
        velocidad,
      ),
    );
    const final = await seguirTrabajo(job_id, (nuevo) => {
      if (vigente()) usarEnsayo.setState({ trabajo: nuevo });
      // Se cambió de idea antes de conocer el trabajo.
      else llamar((api) => api.cancelar_trabajo(job_id)).catch(console.error);
    });
    if (!vigente()) return;
    if (final.estado === "completado") {
      const { audio: direccion } = final.resultado as AudioLento;
      const audio = await leerAudio(reproductor.contexto, direccion);
      if (!vigente()) return;
      reproductor.ponerLento({ velocidad: velocidad / 100, audio });
      usarEnsayo.setState({ preparando: false, trabajo: null });
    } else {
      usarEnsayo.setState({ ...SIN_LENTA, error: final.error });
    }
  } catch (fallo) {
    if (vigente()) usarEnsayo.setState({ ...SIN_LENTA, error: comoErrorApi(fallo) });
  }
}

const SIN_LENTA = { velocidad: 100, preparando: false, trabajo: null } as const;

const leerRitmo = () => usarProyecto.getState().proyecto?.partitura.ritmo ?? null;

function compasDelRecuadro(): Trozo | null {
  const ritmo = leerRitmo();
  if (!ritmo) return null;
  const { tick } = usarNotas.getState().celda;
  return enCompases(ticksPorCompas(ritmo), tick, tick + 1);
}

function proponerTrozo(): Trozo | null {
  const ritmo = leerRitmo();
  const elegidas = [...usarNotas.getState().seleccion];
  if (!ritmo || !elegidas.length) return compasDelRecuadro();
  const inicio = Math.min(...elegidas.map(({ tick }) => tick));
  const fin = Math.max(...elegidas.map(({ tick, duracion }) => tick + duracion));
  return enCompases(ticksPorCompas(ritmo), inicio, fin);
}

function enCompases(compas: number, inicio: number, fin: number): Trozo {
  return {
    inicio: Math.floor(inicio / compas) * compas,
    fin: Math.ceil(fin / compas) * compas,
  };
}

function aplicarTrozo() {
  const { trozo } = usarEnsayo.getState();
  const { reproductor, escena } = usarProyecto.getState();
  const ritmo = leerRitmo();
  if (!reproductor || !escena) return;
  if (!trozo || !ritmo) return reproductor.ponerTramo(null);
  const inicio = Math.max(0, aSegundos(ritmo, trozo.inicio));
  const fin = Math.min(escena.duracion, aSegundos(ritmo, trozo.fin));
  reproductor.ponerTramo(fin > inicio ? { inicio, fin } : null);
}

let anterior: Reproductor | null = null;

usarProyecto.subscribe((ahora, antes) => {
  if (ahora.reproductor !== antes.reproductor) {
    anterior = ahora.reproductor;
    peticion++;
    usarEnsayo.setState(INICIAL);
  } else if (
    ahora.proyecto?.partitura.ritmo !== antes.proyecto?.partitura.ritmo &&
    usarEnsayo.getState().trozo
  ) {
    aplicarTrozo();
  }
});

usarTransporte.subscribe((ahora, antes) => {
  if (ahora.version === antes.version && ahora.resultado === antes.resultado) return;
  // Al abrir otra canción también cambia, pero entonces se empieza de cero.
  if (usarProyecto.getState().reproductor !== anterior) return;
  if (usarEnsayo.getState().velocidad !== 100) void preparar();
});
