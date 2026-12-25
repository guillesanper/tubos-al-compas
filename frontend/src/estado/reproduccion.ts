import { create } from "zustand";
import { abrirAudio } from "../audio/abrir";
import type { Reproductor } from "../audio/reproductor";
import { tomarTurno } from "../audio/turno";
import { AJUSTES_INICIALES, type AjustesVista } from "../motor-animacion/dibujar";
import type { Cancion, ErrorApi, Escena, Trabajo } from "../puente/contratos";
import { comoErrorApi, ErrorPuente, llamar, seguirTrabajo } from "../puente/puente";
import { type AspectoTubo, type AspectoTubos, personalizar } from "./tubos";

export interface Ajustes extends AjustesVista {
  /** Segundos que se retrasa la imagen para que coincida con lo que se oye. */
  latencia: number;
}

interface Estado {
  /** Tal como llega del backend. Se pide una sola vez por sesión. */
  cancion: Cancion | null;
  /** La de la canción, con los nombres y colores elegidos. Es la que se dibuja. */
  escena: Escena | null;
  reproductor: Reproductor | null;
  trabajo: Trabajo | null;
  abriendo: boolean;
  error: ErrorApi | null;
  marcha: "detenida" | "en_marcha" | "en_pausa";
  /** Instante en el que está la pausa. En marcha manda el reloj del audio. */
  pausa: number;
  ajustes: Ajustes;
  aspecto: AspectoTubos;
  abrirDemostracion: () => Promise<void>;
  reproducir: () => void;
  pausar: () => void;
  detener: () => void;
  buscar: (t: number) => void;
  terminar: () => void;
  ajustar: (cambios: Partial<Ajustes>) => void;
  cambiarTubo: (midi: number, cambios: Partial<AspectoTubo>) => void;
  restaurarTubos: () => void;
}

async function pedirDemostracion(alCambiar: (trabajo: Trabajo) => void): Promise<Cancion> {
  const { job_id } = await llamar((api) => api.preparar_demostracion());
  const final = await seguirTrabajo(job_id, alCambiar);
  if (final.estado === "completado") return final.resultado as Cancion;
  throw new ErrorPuente(
    final.error ?? {
      codigo: "demostracion_cancelada",
      mensaje: "La demostración no ha llegado a crearse.",
      solucion: "Vuelve a abrirla.",
    },
  );
}

export const usarReproduccion = create<Estado>()((poner, leer) => ({
  cancion: null,
  escena: null,
  reproductor: null,
  trabajo: null,
  abriendo: false,
  error: null,
  marcha: "detenida",
  pausa: 0,
  ajustes: { ...AJUSTES_INICIALES, latencia: 0 },
  aspecto: {},

  abrirDemostracion: async () => {
    if (leer().abriendo || leer().reproductor) return;
    poner({ abriendo: true, trabajo: null, error: null });
    try {
      // Si lo que falló fue el audio, la canción ya está: no se crea otra.
      const cancion = leer().cancion ?? (await pedirDemostracion((trabajo) => poner({ trabajo })));
      poner({ cancion });
      const reproductor = await abrirAudio(cancion.audio);
      poner({ reproductor, escena: personalizar(cancion.escena, leer().aspecto) });
    } catch (fallo) {
      poner({ error: comoErrorApi(fallo) });
    } finally {
      poner({ abriendo: false });
    }
  },

  reproducir: () => {
    const { reproductor, escena, marcha, ajustes } = leer();
    if (!reproductor || !escena || marcha === "en_marcha") return;
    tomarTurno(leer().pausar);
    const t = leerPosicion();
    reproductor.reproducir(t < escena.duracion ? t : -ajustes.anticipacion);
    poner({ marcha: "en_marcha" });
  },

  pausar: () => {
    if (leer().marcha !== "en_marcha") return;
    const pausa = leerPosicion();
    leer().reproductor?.callar();
    poner({ marcha: "en_pausa", pausa });
  },

  detener: () => {
    leer().reproductor?.callar();
    poner({ marcha: "detenida" });
  },

  buscar: (t) => {
    const { reproductor, escena, marcha, ajustes } = leer();
    if (!reproductor || !escena) return;
    const destino = Math.min(escena.duracion, Math.max(-ajustes.anticipacion, t));
    if (marcha === "en_marcha") reproductor.reproducir(destino);
    else poner({ marcha: "en_pausa", pausa: destino });
  },

  // El audio no se corta: con la imagen adelantada aún queda un poco por sonar.
  terminar: () => {
    const { escena } = leer();
    if (escena) poner({ marcha: "en_pausa", pausa: escena.duracion });
  },

  ajustar: (cambios) => {
    const ajustes = { ...leer().ajustes, ...cambios };
    poner({ ajustes, pausa: Math.max(leer().pausa, -ajustes.anticipacion) });
  },

  cambiarTubo: (midi, cambios) => {
    const { cancion, aspecto: anterior } = leer();
    const aspecto = { ...anterior, [midi]: { ...anterior[midi], ...cambios } };
    poner({ aspecto, escena: cancion && personalizar(cancion.escena, aspecto) });
  },

  restaurarTubos: () => {
    const { cancion } = leer();
    poner({ aspecto: {}, escena: cancion && cancion.escena });
  },
}));

/**
 * Instante que toca dibujar. No se guarda en el estado: en marcha cambia en cada
 * fotograma y se calcula siempre desde el reloj del audio.
 */
export function leerPosicion(): number {
  const { marcha, pausa, ajustes, escena, reproductor } = usarReproduccion.getState();
  if (marcha === "en_marcha" && reproductor && escena) {
    return Math.min(escena.duracion, reproductor.posicion(ajustes.latencia));
  }
  return marcha === "en_pausa" ? pausa : -ajustes.anticipacion;
}
