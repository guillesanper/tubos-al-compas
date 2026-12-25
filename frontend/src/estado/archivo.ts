import { create } from "zustand";
import type {
  ContenidoProyecto,
  CopiaEncontrada,
  Destino,
  ErrorApi,
  Trabajo,
} from "../puente/contratos";
import { comoErrorApi, llamar, seguirTrabajo } from "../puente/puente";
import { leerNotasConToma, usarGrabacion } from "./grabacion";
import { type Apertura, usarProyecto } from "./proyecto";
import { usarReproduccion } from "./reproduccion";
import { usarTransporte } from "./transporte";
import { describirAspecto } from "./tubos";

/** Milisegundos desde el primer cambio hasta la copia automática. */
export const ESPERA_COPIA = 5000;

type Accion = () => unknown;

interface Estado {
  /** Dónde está guardado. Nulo si todavía no lo está. */
  archivo: Destino | null;
  sinGuardar: boolean;
  /** Desde que se abre el diálogo hasta que el archivo está escrito. */
  guardando: boolean;
  trabajo: Trabajo | null;
  error: ErrorApi | null;
  /** La copia automática no se ha podido hacer. */
  errorCopia: ErrorApi | null;
  /** Lo que se hará en cuanto se decida qué pasa con los cambios. */
  pendiente: Accion | null;
  /** La que quedó de una vez que la aplicación se cerró mal. */
  copia: CopiaEncontrada | null;
  /** Devuelve si ha quedado guardado. */
  guardar: () => Promise<boolean>;
  guardarComo: () => Promise<boolean>;
  cancelar: () => Promise<void>;
  /** Hace algo que quita lo que hay abierto. Con cambios sin guardar, antes pregunta. */
  conPermiso: (accion: Accion) => void;
  responder: (respuesta: "guardar" | "no_guardar" | "seguir") => Promise<void>;
  buscarCopia: () => Promise<void>;
  recuperar: () => void;
  descartarCopia: () => Promise<void>;
}

/** Todo lo que se guarda, tal como está ahora. La canción y el archivo de la imagen los pone Python. */
export function leerContenido(): ContenidoProyecto | null {
  const { proyecto, titulo, aspecto, tubos, imagen } = usarProyecto.getState();
  if (!proyecto) return null;
  const { resultado, version } = usarTransporte.getState();
  const { anticipacion, fondo } = usarReproduccion.getState().ajustes;
  return {
    titulo,
    // Con lo que se esté grabando, por si se cierra antes de terminar.
    partitura: { ...proyecto.partitura, notas: [...leerNotasConToma()] },
    tono: resultado && {
      semitonos: resultado.semitonos,
      variante: resultado.variante,
      se_oye: version === "transportada",
    },
    tubos: describirAspecto(aspecto),
    ajustes: { anticipacion, fondo },
    instrumento: { tubos: [...tubos] },
    imagen: imagen && { id: imagen.id, nombre: imagen.nombre, velo: imagen.velo },
  };
}

const enTexto = () => JSON.stringify(leerContenido());

/** Lo que hay en el archivo. Nulo si no coincide con nada de lo que ha habido abierto. */
let guardado: string | null = null;
/** Lo que hay en la copia automática. */
let copiado: string | null = null;
let abierto: Apertura = usarProyecto.getState().apertura;
let reloj: ReturnType<typeof setTimeout> | undefined;
/** Las llamadas de la copia van de una en una y en orden: la última es la que vale. */
let cola: Promise<unknown> = Promise.resolve();

export const usarArchivo = create<Estado>()((poner, leer) => {
  const guardarEn = async (elegido: Destino | null): Promise<boolean> => {
    const { proyecto, titulo, apertura, abriendo } = usarProyecto.getState();
    if (!proyecto || abriendo || leer().guardando) return false;
    poner({ guardando: true, trabajo: null, error: null });
    try {
      const propuesto = titulo.trim() || proyecto.cancion.nombre;
      const archivo =
        elegido ?? (await llamar((api) => api.elegir_archivo_proyecto(propuesto))).destino;
      if (!archivo) return false;
      // Mientras se escribe se puede seguir cambiando: eso queda sin guardar.
      const contenido = leerContenido()!;
      const { job_id } = await llamar((api) =>
        api.guardar_proyecto(proyecto.cancion.audio, archivo.id, contenido),
      );
      const final = await seguirTrabajo(job_id, (trabajo) => poner({ trabajo }));
      if (final.estado !== "completado") {
        poner({ error: final.error });
        return false;
      }
      if (usarProyecto.getState().apertura === apertura) {
        guardado = JSON.stringify(contenido);
        poner({ archivo });
        revisar();
      }
      return true;
    } catch (fallo) {
      poner({ error: comoErrorApi(fallo) });
      return false;
    } finally {
      poner({ guardando: false, trabajo: null });
    }
  };

  return {
    archivo: null,
    sinGuardar: false,
    guardando: false,
    trabajo: null,
    error: null,
    errorCopia: null,
    pendiente: null,
    copia: null,

    guardar: () => guardarEn(leer().archivo),
    guardarComo: () => guardarEn(null),

    cancelar: async () => {
      const { trabajo, guardando } = leer();
      if (!trabajo || !guardando) return;
      try {
        await llamar((api) => api.cancelar_trabajo(trabajo.job_id));
      } catch (fallo) {
        poner({ error: comoErrorApi(fallo) });
      }
    },

    conPermiso: (accion) => {
      if (leer().guardando || usarProyecto.getState().abriendo) return;
      if (leer().sinGuardar) poner({ pendiente: accion });
      else void accion();
    },

    responder: async (respuesta) => {
      const accion = leer().pendiente;
      poner({ pendiente: null });
      if (respuesta === "no_guardar" || (respuesta === "guardar" && (await leer().guardar()))) {
        await accion?.();
      } else {
        // Si se estaba cerrando la ventana, la próxima vez hay que preguntar de nuevo.
        anunciar(leer().sinGuardar);
      }
    },

    buscarCopia: async () => {
      try {
        poner({ copia: (await llamar((api) => api.buscar_copia())).copia });
      } catch (fallo) {
        poner({ error: comoErrorApi(fallo) });
      }
    },

    recuperar: () =>
      leer().conPermiso(async () => {
        if (!(await usarProyecto.getState().recuperarCopia())) return;
        // La encontrada no se quita hasta que lo recuperado tiene la suya.
        if (await copiarAhora()) await leer().descartarCopia();
      }),

    descartarCopia: async () => {
      try {
        await llamar((api) => api.descartar_copia());
        poner({ copia: null });
      } catch (fallo) {
        poner({ error: comoErrorApi(fallo) });
      }
    },
  };
});

function encolar<T>(tarea: () => Promise<T>): Promise<T> {
  const hecha = cola.then(tarea);
  cola = hecha.catch(() => {});
  return hecha;
}

function anunciar(sinGuardar: boolean) {
  encolar(() => llamar((api) => api.anunciar_cambios(sinGuardar))).catch(console.error);
}

/** Hace la copia automática, si hay algo nuevo que copiar. Dice si está al día. */
function copiarAhora(): Promise<boolean> {
  clearTimeout(reloj);
  reloj = undefined;
  return encolar(async () => {
    revisar();
    const { proyecto } = usarProyecto.getState();
    const { sinGuardar, archivo } = usarArchivo.getState();
    const contenido = leerContenido();
    const texto = enTexto();
    if (!proyecto || !contenido || !sinGuardar || texto === copiado) return true;
    try {
      await llamar((api) =>
        api.guardar_copia(proyecto.cancion.audio, archivo?.id ?? "", contenido),
      );
      copiado = texto;
      usarArchivo.setState({ errorCopia: null });
      return true;
    } catch (fallo) {
      usarArchivo.setState({ errorCopia: comoErrorApi(fallo) });
      return false;
    }
  });
}

/** Mira si lo que hay es distinto de lo guardado. Volver atrás también lo deja igual. */
function revisar() {
  const { apertura } = usarProyecto.getState();
  const texto = enTexto();
  if (apertura !== abierto) {
    abierto = apertura;
    guardado = apertura.recuperado ? null : texto;
    copiado = null;
    clearTimeout(reloj);
    reloj = undefined;
    usarArchivo.setState({ archivo: apertura.guardado?.archivo ?? null, error: null, errorCopia: null });
  }
  const sinGuardar = usarProyecto.getState().proyecto !== null && texto !== guardado;
  if (sinGuardar !== usarArchivo.getState().sinGuardar) {
    usarArchivo.setState({ sinGuardar });
    if (!sinGuardar) {
      copiado = null;
      usarArchivo.setState({ errorCopia: null });
    }
    anunciar(sinGuardar);
  }
  if (sinGuardar && texto !== copiado) reloj ??= setTimeout(() => void copiarAhora(), ESPERA_COPIA);
}

let porRevisar = false;

/** Un cambio puede tocar varios estados seguidos: se mira cuando han terminado todos. */
function alCambiar() {
  if (porRevisar) return;
  porRevisar = true;
  queueMicrotask(() => {
    porRevisar = false;
    revisar();
  });
}

usarProyecto.subscribe((ahora, antes) => {
  if (
    ahora.apertura !== antes.apertura ||
    ahora.proyecto?.partitura !== antes.proyecto?.partitura ||
    ahora.titulo !== antes.titulo ||
    ahora.aspecto !== antes.aspecto ||
    ahora.tubos !== antes.tubos ||
    ahora.imagen !== antes.imagen
  ) {
    alCambiar();
  }
});
usarTransporte.subscribe((ahora, antes) => {
  if (ahora.resultado !== antes.resultado || ahora.version !== antes.version) alCambiar();
});
usarReproduccion.subscribe((ahora, antes) => {
  if (ahora.ajustes !== antes.ajustes) alCambiar();
});

usarGrabacion.subscribe((ahora, antes) => {
  if (ahora.toma !== antes.toma) alCambiar();
});

/** Atiende a la ventana, que avisa cuando se quiere cerrar con cambios sin guardar. */
export function atenderCierre(): () => void {
  const alCerrar = () => {
    // Por si se insiste en cerrar sin responder.
    void copiarAhora();
    usarArchivo.setState({ pendiente: () => llamar((api) => api.cerrar_ventana()) });
  };
  window.addEventListener("cerrar", alCerrar);
  return () => window.removeEventListener("cerrar", alCerrar);
}
