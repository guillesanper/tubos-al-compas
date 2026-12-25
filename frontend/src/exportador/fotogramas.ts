/** Dibuja los fotogramas y, para el plan B, los envía a FFmpeg. Se ejecuta en el worker. */

import { dibujar } from "../motor-animacion/dibujar";
import { crearEnvio } from "./envio";
import { contarFotogramas, instanteDelFotograma } from "./formato";
import type { Encargo, VideoCreado } from "./mensajes";
import { aYuv420 } from "./yuv";

type AlAvanzar = (hechos: number, total: number) => void;

/** Uno se envía mientras se dibuja el siguiente. Cada uno ocupa unos 3 MB a 1080p. */
const FOTOGRAMAS_EN_ESPERA = 2;

/**
 * Dibuja todos los fotogramas, en orden, y espera a que `entregar` termine con cada uno.
 * Lo usan las dos vías: así dan los mismos fotogramas. Devuelve cuántos son.
 */
export async function dibujarFotogramas(
  { escena, ajustes, formato: { fps } }: Encargo,
  contexto: OffscreenCanvasRenderingContext2D,
  entregar: (n: number) => Promise<void>,
  alAvanzar: AlAvanzar,
): Promise<number> {
  const { anticipacion } = ajustes;
  const total = contarFotogramas(escena.duracion, fps, anticipacion);
  for (let n = 0; n < total; n++) {
    const t = instanteDelFotograma(n, fps, anticipacion);
    dibujar(contexto, escena, t, ajustes);
    await entregar(n);
    // Dos avisos por segundo de vídeo bastan para la barra de progreso.
    if ((n + 1) % (fps / 2) === 0) alAvanzar(n + 1, total);
  }
  return total;
}

/** Envía los fotogramas sin comprimir. Si FFmpeg va más lento, el dibujo lo espera. */
export async function enviarFotogramas(
  encargo: Encargo,
  alAvanzar: AlAvanzar,
): Promise<VideoCreado> {
  const { ancho, alto } = encargo.formato;
  const lienzo = new OffscreenCanvas(ancho, alto);
  // Cada fotograma se lee entero: es más rápido si no está en la tarjeta gráfica.
  const contexto = lienzo.getContext("2d", { alpha: false, willReadFrequently: true })!;
  let tamano = 0;
  const envio = crearEnvio(
    encargo.direccion,
    (fin) => {
      tamano = fin;
    },
    FOTOGRAMAS_EN_ESPERA,
  ).getWriter();
  const fotogramas = await dibujarFotogramas(
    encargo,
    contexto,
    async (n) => {
      const { data } = contexto.getImageData(0, 0, ancho, alto);
      const fotograma = aYuv420(data, ancho, alto);
      // Un fallo al enviar sale en la siguiente espera, o al cerrar.
      envio.write({ data: fotograma, position: n * fotograma.byteLength }).catch(() => {});
      await envio.ready;
    },
    alAvanzar,
  );
  await envio.close();
  alAvanzar(fotogramas, fotogramas);
  return { fotogramas, tamano };
}
