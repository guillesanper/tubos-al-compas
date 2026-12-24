import type { ErrorApi } from "../puente/contratos";
import { type Formato, tasaDeBits } from "./formato";

/** No llega al usuario: con este código, `exportarVideo` pasa a FFmpeg. */
export const SIN_H264: ErrorApi = {
  codigo: "h264_no_disponible",
  mensaje: "Este equipo no puede crear vídeo H.264 con el tamaño y los fotogramas elegidos.",
  solucion:
    "Prueba con 720p a 30 fotogramas por segundo. Si tampoco funciona, actualiza Windows, " +
    "WebView2 y el controlador de la tarjeta gráfica.",
};

// High, Main y Baseline, del que mejor comprime al más compatible.
const PERFILES = ["6400", "4d00", "4200"] as const;

/** El nivel limita los píxeles por segundo. Se pide el más bajo que alcanza. */
function nivel({ alto, fps }: Formato): string {
  if (alto === 720) return fps === 30 ? "1f" : "20";
  return fps === 30 ? "28" : "2a";
}

/** Configuración de H.264 que admite este equipo, o `null` si no hay ninguna. */
export async function buscarConfiguracion(formato: Formato): Promise<VideoEncoderConfig | null> {
  if (typeof VideoEncoder === "undefined") return null;
  for (const perfil of PERFILES) {
    const configuracion: VideoEncoderConfig = {
      codec: `avc1.${perfil}${nivel(formato)}`,
      width: formato.ancho,
      height: formato.alto,
      framerate: formato.fps,
      bitrate: tasaDeBits(formato),
      bitrateMode: "variable",
      // En «realtime» el codificador puede descartar fotogramas.
      latencyMode: "quality",
      avc: { format: "avc" },
    };
    try {
      if ((await VideoEncoder.isConfigSupported(configuracion)).supported) return configuracion;
    } catch (fallo) {
      console.error(fallo);
    }
  }
  return null;
}

/** Para elegir la vía antes de empezar. */
export async function admiteH264(formato: Formato): Promise<boolean> {
  return (await buscarConfiguracion(formato)) !== null;
}
