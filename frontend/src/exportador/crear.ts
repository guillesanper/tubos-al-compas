/** Crea el vídeo con WebCodecs, sin audio, y lo envía. Se ejecuta en el worker. */

import {
  EncodedPacket,
  EncodedVideoPacketSource,
  Mp4OutputFormat,
  Output,
  StreamTarget,
} from "mediabunny";
import { ErrorPuente } from "../puente/puente";
import { Codificador } from "./codificador";
import { buscarConfiguracion, SIN_H264 } from "./compatibilidad";
import { crearEnvio, TAMANO_TROZO } from "./envio";
import { dibujarFotogramas } from "./fotogramas";
import type { Encargo, VideoCreado } from "./mensajes";

export async function crearVideo(
  encargo: Encargo,
  alAvanzar: (hechos: number, total: number) => void,
): Promise<VideoCreado> {
  const { formato, direccion } = encargo;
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
  const total = await dibujarFotogramas(
    encargo,
    contexto,
    (n) => codificador.codificar(lienzo, n),
    alAvanzar,
  );
  await codificador.terminar();
  if (codificados !== total) {
    throw new Error(`Han salido ${codificados} fotogramas de ${total}.`);
  }
  await salida.finalize();
  alAvanzar(total, total);
  return { fotogramas: total, tamano };
}
