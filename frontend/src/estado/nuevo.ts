import { create } from "zustand";
import type { CancionElegida, ErrorApi } from "../puente/contratos";
import { comoErrorApi, llamar } from "../puente/puente";
import type { TipoCompas } from "../ritmo/cuentas";
import { usarProyecto } from "./proyecto";
import { usarRitmo } from "./ritmo";

interface Estado {
  /** Si se ve el formulario. */
  abierto: boolean;
  nombre: string;
  cancion: CancionElegida | null;
  compas: TipoCompas;
  /** Mientras está abierto el diálogo del sistema. */
  eligiendo: boolean;
  error: ErrorApi | null;
  abrir: () => void;
  /** Mientras se prepara la canción, primero la cancela y deja el formulario. */
  cerrar: () => void;
  ponerNombre: (nombre: string) => void;
  ponerCompas: (compas: TipoCompas) => void;
  elegirCancion: () => Promise<void>;
  /** Si falla, el formulario se queda como estaba para corregirlo. */
  crear: () => Promise<void>;
}

const VACIO = {
  nombre: "",
  cancion: null,
  compas: { numerador: 4, denominador: 4 },
  error: null,
} as const;

/** Lo que se dice de la última canción no vale para la siguiente. */
const olvidarAnterior = () => usarProyecto.setState({ trabajo: null, error: null });

/** El formulario con el que se empieza un proyecto. */
export const usarNuevo = create<Estado>()((poner, leer) => ({
  ...VACIO,
  abierto: false,
  eligiendo: false,

  abrir: () => {
    if (leer().abierto || usarProyecto.getState().abriendo) return;
    olvidarAnterior();
    poner({ ...VACIO, abierto: true });
  },

  cerrar: () => {
    if (usarProyecto.getState().abriendo) return void usarProyecto.getState().cancelar();
    olvidarAnterior();
    poner({ abierto: false });
  },

  ponerNombre: (nombre) => poner({ nombre }),
  ponerCompas: (compas) => poner({ compas }),

  elegirCancion: async () => {
    if (leer().eligiendo || usarProyecto.getState().abriendo) return;
    poner({ eligiendo: true, error: null });
    try {
      const { cancion } = await llamar((api) => api.elegir_cancion());
      if (!cancion) return;
      olvidarAnterior();
      const { nombre, cancion: anterior } = leer();
      // El nombre que se haya escrito no se toca.
      const propuesto = !nombre.trim() || nombre === anterior?.nombre;
      poner({ cancion, nombre: propuesto ? cancion.nombre : nombre });
    } catch (fallo) {
      poner({ error: comoErrorApi(fallo) });
    } finally {
      poner({ eligiendo: false });
    }
  },

  crear: async () => {
    const { cancion, nombre, compas, eligiendo } = leer();
    if (!cancion || eligiendo) return;
    if (!(await usarProyecto.getState().crear(cancion.id, nombre, compas))) return;
    // Sin ritmo no hay dónde apuntarlo: vale para cuando se marque.
    if (!usarProyecto.getState().proyecto?.partitura.ritmo) {
      usarRitmo.getState().elegirCompas(compas);
    }
    poner({ abierto: false });
  },
}));
