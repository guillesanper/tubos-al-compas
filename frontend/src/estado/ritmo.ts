import { create } from "zustand";
import type { ErrorApi, Ritmo } from "../puente/contratos";
import { comoErrorApi, llamar } from "../puente/puente";
import {
  anadirPulsacion,
  leerTempo,
  MARGEN_A_MANO,
  negrasPorMinuto,
  pulsosPorMinuto,
  tempoDePulsaciones,
  type TipoCompas,
} from "../ritmo/cuentas";
import { usarProyecto } from "./proyecto";

/** Lo que se puede elegir antes de conocer el tempo. */
type Preparado = TipoCompas & Pick<Ritmo, "compas_1">;

interface Estado {
  /** Lo que valdrá en cuanto haya tempo. Con tempo, manda el ritmo del proyecto. */
  preparado: Preparado;
  /** Instantes de las pulsaciones, en milisegundos. */
  pulsaciones: readonly number[];
  metronomo: boolean;
  /** El que se encontró al abrir la canción, para poder volver a él. */
  detectado: Ritmo | null;
  error: ErrorApi | null;
  elegirCompas: (tipo: TipoCompas) => void;
  /** Devuelve si lo escrito es un tempo. */
  escribirTempo: (texto: string) => boolean;
  pulsar: (instante: number) => void;
  marcarPrimero: (t: number) => void;
  marcarOtro: (t: number) => Promise<void>;
  /** Cambia el ritmo entero: el doble, la mitad, otro pulso o el detectado. */
  corregir: (ritmo: Ritmo) => void;
  ponerMetronomo: (metronomo: boolean) => void;
}

const INICIAL = {
  preparado: { numerador: 4, denominador: 4, compas_1: 0 },
  pulsaciones: [],
  detectado: null,
  error: null,
} as const;

const leerRitmo = () => usarProyecto.getState().proyecto?.partitura.ritmo ?? null;

export const usarRitmo = create<Estado>()((poner, leer) => {
  const cambiar = (cambios: Partial<Ritmo>) => {
    const { preparado } = leer();
    const { numerador, denominador, compas_1 } = { ...preparado, ...cambios };
    poner({ preparado: { numerador, denominador, compas_1 }, error: null });
    const ritmo = { ...preparado, ...leerRitmo(), ...cambios };
    if (completo(ritmo)) usarProyecto.getState().cambiarPartitura({ ritmo });
  };
  const ponerTempo = (pulsos: number, margen: number) =>
    cambiar({ negras_por_minuto: negrasPorMinuto(pulsos, leer().preparado), margen });

  return {
    ...INICIAL,
    metronomo: false,

    elegirCompas: (tipo) => {
      const ritmo = leerRitmo();
      // Se conserva la velocidad del pulso, que es lo que se ha marcado.
      const tempo = ritmo && { negras_por_minuto: negrasPorMinuto(pulsosPorMinuto(ritmo), tipo) };
      cambiar({ ...tipo, ...tempo });
    },

    escribirTempo: (texto) => {
      const tempo = leerTempo(texto);
      if (tempo) {
        poner({ pulsaciones: [] });
        ponerTempo(tempo.pulsos, tempo.margen);
      }
      return tempo !== null;
    },

    pulsar: (instante) => {
      const pulsaciones = anadirPulsacion(leer().pulsaciones, instante);
      poner({ pulsaciones });
      const tempo = tempoDePulsaciones(pulsaciones);
      if (tempo) ponerTempo(tempo, MARGEN_A_MANO);
    },

    marcarPrimero: (t) => cambiar({ compas_1: Math.max(0, t) }),

    marcarOtro: async (t) => {
      const ritmo = leerRitmo();
      if (!ritmo) return;
      try {
        const ajustado = await llamar((api) => api.ajustar_tempo(ritmo, t));
        // Mientras tanto se ha podido cambiar algo.
        if (leerRitmo() === ritmo) cambiar(ajustado);
      } catch (fallo) {
        poner({ error: comoErrorApi(fallo) });
      }
    },

    corregir: (ritmo) => {
      poner({ pulsaciones: [] });
      cambiar(ritmo);
    },

    ponerMetronomo: (metronomo) => poner({ metronomo }),
  };
});

function completo(ritmo: Preparado & Partial<Ritmo>): ritmo is Ritmo {
  return ritmo.negras_por_minuto !== undefined;
}

function ponerPulsos() {
  const { escena, reproductor } = usarProyecto.getState();
  reproductor?.ponerPulsos(usarRitmo.getState().metronomo && escena ? escena.pulsos : []);
}

usarProyecto.subscribe((ahora, antes) => {
  if (ahora.reproductor !== antes.reproductor) {
    const ritmo = leerRitmo();
    const { numerador, denominador, compas_1 } = ritmo ?? INICIAL.preparado;
    usarRitmo.setState({
      ...INICIAL,
      preparado: { numerador, denominador, compas_1 },
      detectado: ahora.proyecto?.deteccion === "encontrado" ? ritmo : null,
    });
  }
  if (ahora.reproductor !== antes.reproductor || ahora.escena?.pulsos !== antes.escena?.pulsos) {
    ponerPulsos();
  }
});
usarRitmo.subscribe((ahora, antes) => {
  if (ahora.metronomo !== antes.metronomo) ponerPulsos();
});
