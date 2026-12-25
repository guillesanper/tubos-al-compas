import { create } from "zustand";
import { usarGrabacion } from "./grabacion";
import { usarProyecto } from "./proyecto";
import { usarReproduccion } from "./reproduccion";

/** Medir lo que tarda este equipo, y quien toca, desde que suena un clic hasta la tecla. */

/** Segundos entre clics. Deja sitio para el retraso de unos altavoces Bluetooth. */
export const ENTRE_CLICS = 0.75;
/** Los primeros son para coger el pulso. */
const DE_PRUEBA = 4;
export const QUE_CUENTAN = 12;
const MINIMO = 8;
/** Lo más que puede adelantarse una pulsación, en segundos. Lo demás es retraso. */
const ADELANTO = 0.2;
/** Lo que se separan del centro la mitad de las pulsaciones, en segundos, para fiarse. */
const DISPERSION = 0.04;

/** En segundos. */
export const RETRASO_MINIMO = -0.1;
export const RETRASO_MAXIMO = 0.5;

interface Estado {
  midiendo: boolean;
  /** Segundos que se ha separado cada pulsación de su clic. */
  golpes: readonly number[];
  resultado: "medido" | "pocas" | "irregular" | null;
  medir: () => void;
  pulsar: (marca: number) => void;
  dejar: () => void;
}

let instanteDe: ((marca: number) => number) | null = null;
let reloj: ReturnType<typeof setTimeout> | undefined;

export const usarRetraso = create<Estado>()((poner, leer) => {
  const terminar = () => {
    const golpes = leer().golpes;
    leer().dejar();
    if (golpes.length < MINIMO) return poner({ resultado: "pocas" });
    const centro = mediana(golpes);
    if (mediana(golpes.map((golpe) => Math.abs(golpe - centro))) > DISPERSION) {
      return poner({ resultado: "irregular" });
    }
    // La latencia ya se descuenta aparte.
    const retraso = centro - usarReproduccion.getState().ajustes.latencia;
    const acotado = Math.min(RETRASO_MAXIMO, Math.max(RETRASO_MINIMO, retraso));
    usarGrabacion.getState().ponerRetraso(Math.round(acotado * 200) / 200);
    poner({ resultado: "medido" });
  };

  return {
    midiendo: false,
    golpes: [],
    resultado: null,

    medir: () => {
      const { reproductor } = usarProyecto.getState();
      if (!reproductor || leer().midiendo) return;
      usarReproduccion.getState().pausar();
      const pulsos = Array.from({ length: DE_PRUEBA + QUE_CUENTAN }, (_, i) => ({
        t: i * ENTRE_CLICS,
        numero: (i % 4) + 1,
      }));
      instanteDe = reproductor.contar(pulsos);
      reloj = setTimeout(terminar, 1000 * (pulsos.length + 0.5) * ENTRE_CLICS);
      poner({ midiendo: true, golpes: [], resultado: null });
    },

    pulsar: (marca) => {
      if (!instanteDe) return;
      const t = instanteDe(marca);
      const clic = Math.floor((t + ADELANTO) / ENTRE_CLICS);
      if (clic < DE_PRUEBA || clic >= DE_PRUEBA + QUE_CUENTAN) return;
      poner({ golpes: [...leer().golpes, t - clic * ENTRE_CLICS] });
    },

    dejar: () => {
      if (!leer().midiendo) return;
      clearTimeout(reloj);
      instanteDe = null;
      // Si ya suena la canción, los clics se han callado al empezar.
      if (usarReproduccion.getState().marcha !== "en_marcha") {
        usarProyecto.getState().reproductor?.callar();
      }
      poner({ midiendo: false });
    },
  };
});

function mediana(valores: readonly number[]): number {
  const orden = valores.toSorted((a, b) => a - b);
  const medio = orden.length >> 1;
  return orden.length % 2 ? orden[medio]! : (orden[medio - 1]! + orden[medio]!) / 2;
}

usarReproduccion.subscribe((ahora) => {
  if (ahora.marcha === "en_marcha") usarRetraso.getState().dejar();
});
usarProyecto.subscribe((ahora, antes) => {
  if (ahora.reproductor !== antes.reproductor) usarRetraso.getState().dejar();
});
