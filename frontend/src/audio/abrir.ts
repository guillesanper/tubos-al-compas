import type { ErrorApi, Onda } from "../puente/contratos";
import { descargar } from "../puente/descargar";
import { ErrorPuente } from "../puente/puente";
import { crearOnda, type DatosOnda } from "../ritmo/onda";
import { Reproductor } from "./reproductor";

const SIN_AUDIO: ErrorApi = {
  codigo: "audio_no_disponible",
  mensaje: "No se ha podido cargar el audio de la canción.",
  solucion: "Inténtalo de nuevo. Si se repite, reinicia la aplicación.",
};

const descargarBytes = (direccion: string) =>
  descargar(direccion, (respuesta) => respuesta.arrayBuffer(), SIN_AUDIO);

/** Descarga el audio del servidor local y lo deja listo para reproducir. */
export async function abrirAudio(direccion: string): Promise<Reproductor> {
  const contexto = new AudioContext();
  try {
    return new Reproductor(contexto, await leerAudio(contexto, direccion));
  } catch (fallo) {
    await contexto.close();
    throw fallo;
  }
}

/** Descarga la forma de onda, para dibujarla. */
export async function leerOnda(onda: Onda): Promise<DatosOnda> {
  const datos = await descargarBytes(onda.direccion);
  return crearOnda(new Int8Array(datos), onda.tramos_por_segundo);
}

/** Descarga y decodifica un audio para un contexto que ya existe. */
export async function leerAudio(contexto: AudioContext, direccion: string): Promise<AudioBuffer> {
  const datos = await descargarBytes(direccion);
  try {
    return await contexto.decodeAudioData(datos);
  } catch (fallo) {
    console.error(fallo);
    throw new ErrorPuente({
      codigo: "audio_no_valido",
      mensaje: "No se puede leer el audio de la canción.",
      solucion: "Vuelve a abrirla. Si se repite, reinicia la aplicación.",
    });
  }
}
