import { create } from "zustand";
import { exportarVideo } from "../exportador/exportar";
import { FOTOGRAMAS_POR_SEGUNDO, type Formato, RESOLUCIONES } from "../exportador/formato";
import type { Via } from "../exportador/mensajes";
import type { ErrorApi, Trabajo, VideoGuardado } from "../puente/contratos";
import { comoErrorApi, llamar, seguirTrabajo } from "../puente/puente";
import { escenaAlDia, usarProyecto } from "./proyecto";
import { usarReproduccion } from "./reproduccion";
import { leerAudioElegido } from "./transporte";

export const FORMATOS: readonly Formato[] = RESOLUCIONES.flatMap((resolucion) =>
  FOTOGRAMAS_POR_SEGUNDO.map((fps) => ({ ...resolucion, fps })),
);

interface Estado {
  formato: Formato;
  /** Primero se elige dónde guardar, luego se crea el vídeo y al final se une el audio. */
  fase: "parada" | "destino" | "video" | "union";
  /** Fotogramas hechos y totales. El total es 0 hasta que se conoce. */
  fotogramas: { hechos: number; total: number };
  /** Cómo se crea la imagen. Nula hasta que se decide. */
  via: Via | null;
  union: Trabajo | null;
  cancelando: boolean;
  cancelada: boolean;
  guardado: VideoGuardado | null;
  error: ErrorApi | null;
  elegirFormato: (cambios: { alto?: Formato["alto"]; fps?: Formato["fps"] }) => void;
  exportar: () => Promise<void>;
  /** Pide la cancelación. Termina cuando `fase` vuelve a ser «parada». */
  cancelar: () => void;
}

/** Cancela la exportación en curso, esté en la parte que esté. */
let control = new AbortController();

const SIN_EMPEZAR = {
  fotogramas: { hechos: 0, total: 0 },
  via: null,
  union: null,
  cancelando: false,
  cancelada: false,
  guardado: null,
  error: null,
} as const;

export const usarExportacion = create<Estado>()((poner, leer) => ({
  formato: FORMATOS.find(({ alto, fps }) => alto === 1080 && fps === 60)!,
  fase: "parada",
  ...SIN_EMPEZAR,

  elegirFormato: (cambios) => {
    const elegido = { ...leer().formato, ...cambios };
    poner({
      formato: FORMATOS.find(({ alto, fps }) => alto === elegido.alto && fps === elegido.fps)!,
    });
  },

  exportar: async () => {
    if (leer().fase !== "parada" || !usarProyecto.getState().escena) return;
    poner({ ...SIN_EMPEZAR, fase: "destino" });
    // Puede quedar por llegar la escena del último cambio.
    if (!(await escenaAlDia())) {
      return poner({ fase: "parada", error: usarProyecto.getState().error });
    }
    const audio = leerAudioElegido();
    const { escena: abierta, imagen } = usarProyecto.getState();
    const escena = abierta!;
    // Se guarda lo que hay ahora: la canción, la imagen y los ajustes pueden cambiar mientras se exporta.
    const { formato } = leer();
    const { anticipacion, fondo } = usarReproduccion.getState().ajustes;
    control = new AbortController();
    const { signal: senal } = control;
    try {
      const { destino } = await llamar((api) => api.elegir_destino(escena.titulo));
      if (!destino) return;
      poner({ fase: "video" });
      const video = await exportarVideo({
        escena,
        ajustes: { anticipacion, fondo, imagen },
        formato,
        senal,
        alElegirVia: (via) => poner({ via, fotogramas: { hechos: 0, total: 0 } }),
        alAvanzar: (hechos, total) => poner({ fotogramas: { hechos, total } }),
      });
      const { fotogramas: total } = video;
      poner({ fase: "union", fotogramas: { hechos: total, total } });
      // El trabajo se queda con el vídeo recibido y lo borra. Por eso se inicia siempre,
      // aunque se acabe de cancelar.
      const { job_id } = await llamar((api) =>
        api.unir_video(
          video.id,
          video.tamano,
          audio!,
          anticipacion,
          total / formato.fps,
          destino.id,
        ),
      );
      const cancelarUnion = () =>
        llamar((api) => api.cancelar_trabajo(job_id)).catch((fallo) =>
          poner({ error: comoErrorApi(fallo) }),
        );
      if (senal.aborted) await cancelarUnion();
      else senal.addEventListener("abort", () => void cancelarUnion(), { once: true });
      const final = await seguirTrabajo(job_id, (union) => poner({ union }));
      if (final.estado === "completado") poner({ guardado: final.resultado as VideoGuardado });
      else poner({ cancelada: final.estado === "cancelado", error: final.error });
    } catch (fallo) {
      if (senal.aborted && fallo === senal.reason) poner({ cancelada: true });
      else poner({ error: comoErrorApi(fallo) });
    } finally {
      poner({ fase: "parada", cancelando: false });
    }
  },

  cancelar: () => {
    const { fase } = leer();
    if (fase !== "video" && fase !== "union") return;
    poner({ cancelando: true });
    control.abort();
  },
}));
