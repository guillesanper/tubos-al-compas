/** Crea el vídeo, sin audio, y lo envía. Se ejecuta en el worker. */

import {
  EncodedPacket,
  EncodedVideoPacketSource,
  Mp4OutputFormat,
  Output,
  StreamTarget,
} from "mediabunny";
import { dibujar } from "../motor-animacion/dibujar";
import { ErrorPuente } from "../puente/puente";
import { Codificador } from "./codificador";
import { buscarConfiguracion, SIN_H264 } from "./compatibilidad";
import { crearEnvio, TAMANO_TROZO } from "./envio";
import { contarFotogramas, instanteDelFotograma } from "./formato";
import type { Encargo, VideoCreado } from "./mensajes";

export async function crearVideo(
  { escena, anticipacion, formato, direccion }: Encargo,
  alAvanzar: (hechos: number, total: number) => void,
): Promise<VideoCreado> {
  const { ancho, alto, fps } = formato;
  const configuracion = await buscarConfiguracion(formato);
  if (!configuracion) throw new ErrorPuente(SIN_H264);

  const lienzo = new OffscreenCanvas(ancho, alto);
  const contexto = lienzo.getContext("2d", { alpha: false })!;

  let tamano = 0;
  const envio = crearEnvio(direccion, (fin) => {
    tamano = Math.max(tamano, fin);
  });
  const salida = new Output({
    // El índice va al final. FFmpeg lo pondrá al principio al unir el audio.
    format: new Mp4OutputFormat({ fastStart: false }),
    target: new StreamTarget(envio, { chunked: true, chunkSize: TAMANO_TROZO }),
  });
  const pista = new EncodedVideoPacketSource("avc");
  salida.addVideoTrack(pista, { frameRate: fps });
  await salida.start();

  let codificados = 0;
  const codificador = new Codificador(configuracion, fps, (trozo, datos) => {
    codificados++;
    return pista.add(EncodedPacket.fromEncodedChunk(trozo), datos);
  });
  const total = contarFotogramas(escena.duracion, fps, anticipacion);
  for (let n = 0; n < total; n++) {
    dibujar(contexto, escena, instanteDelFotograma(n, fps, anticipacion), { anticipacion });
    await codificador.codificar(lienzo, n);
    // Dos avisos por segundo de vídeo bastan para la barra de progreso.
    if ((n + 1) % (fps / 2) === 0) alAvanzar(n + 1, total);
  }
  await codificador.terminar();
  if (codificados !== total) {
    throw new Error(`Han salido ${codificados} fotogramas de ${total}.`);
  }
  await salida.finalize();
  alAvanzar(total, total);
  return { fotogramas: total, tamano };
}
