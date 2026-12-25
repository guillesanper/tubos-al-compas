import { create } from "zustand";
import { AJUSTES_INICIALES, type AjustesVista } from "../motor-animacion/dibujar";
import type { Pulso } from "../puente/contratos";
import { usarProyecto } from "./proyecto";

/** La imagen de fondo no está: es de la canción, y cambia con ella. */
export interface Ajustes extends Omit<AjustesVista, "imagen"> {
  /** Segundos que se retrasa la imagen para que coincida con lo que se oye. */
  latencia: number;
}

interface Estado {
  marcha: "detenida" | "en_marcha" | "en_pausa";
  /** Instante en el que está la pausa. En marcha manda el reloj del audio. */
  pausa: number;
  ajustes: Ajustes;
  reproducir: () => void;
  /** Empieza en ese instante, esté como esté, después de los pulsos de la cuenta atrás. */
  empezarEn: (t: number, cuenta: readonly Pulso[]) => void;
  pausar: () => void;
  detener: () => void;
  buscar: (t: number) => void;
  terminar: () => void;
  ajustar: (cambios: Partial<Ajustes>) => void;
}

export const usarReproduccion = create<Estado>()((poner, leer) => ({
  marcha: "detenida",
  pausa: 0,
  ajustes: {
    anticipacion: AJUSTES_INICIALES.anticipacion,
    fondo: AJUSTES_INICIALES.fondo,
    latencia: 0,
  },

  reproducir: () => {
    const { reproductor, escena } = usarProyecto.getState();
    const { marcha, ajustes } = leer();
    if (!reproductor || !escena || marcha === "en_marcha") return;
    const t = leerPosicion();
    reproductor.reproducir(t < escena.duracion ? t : -ajustes.anticipacion);
    poner({ marcha: "en_marcha" });
  },

  empezarEn: (t, cuenta) => {
    usarProyecto.getState().reproductor?.reproducir(t, cuenta);
    poner({ marcha: "en_marcha" });
  },

  pausar: () => {
    if (leer().marcha !== "en_marcha") return;
    const pausa = leerPosicion();
    usarProyecto.getState().reproductor?.callar();
    poner({ marcha: "en_pausa", pausa });
  },

  detener: () => {
    usarProyecto.getState().reproductor?.callar();
    poner({ marcha: "detenida" });
  },

  buscar: (t) => {
    const { reproductor, escena } = usarProyecto.getState();
    const { marcha, ajustes } = leer();
    if (!reproductor || !escena) return;
    const destino = Math.min(escena.duracion, Math.max(-ajustes.anticipacion, t));
    if (marcha === "en_marcha") reproductor.reproducir(destino);
    else poner({ marcha: "en_pausa", pausa: destino });
  },

  // El audio no se corta: con la imagen adelantada aún queda un poco por sonar.
  terminar: () => {
    const { escena } = usarProyecto.getState();
    if (escena) poner({ marcha: "en_pausa", pausa: escena.duracion });
  },

  ajustar: (cambios) => {
    const ajustes = { ...leer().ajustes, ...cambios };
    poner({ ajustes, pausa: Math.max(leer().pausa, -ajustes.anticipacion) });
  },
}));

// Otra canción empieza parada. Su reproductor es nuevo y todavía no suena.
usarProyecto.subscribe((ahora, antes) => {
  if (ahora.reproductor === antes.reproductor) return;
  usarReproduccion.setState({ marcha: "detenida" });
  const { guardado } = ahora.apertura;
  if (guardado) usarReproduccion.getState().ajustar(guardado.contenido.ajustes);
});

/**
 * Instante que toca dibujar. No se guarda en el estado: en marcha cambia en cada
 * fotograma y se calcula siempre desde el reloj del audio.
 */
export function leerPosicion(): number {
  const { marcha, pausa, ajustes } = usarReproduccion.getState();
  const { escena, reproductor } = usarProyecto.getState();
  if (marcha === "en_marcha" && reproductor && escena) {
    return Math.min(escena.duracion, reproductor.posicion(ajustes.latencia));
  }
  return marcha === "en_pausa" ? pausa : -ajustes.anticipacion;
}
