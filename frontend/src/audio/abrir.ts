import { ErrorPuente } from "../puente/puente";
import { Reproductor } from "./reproductor";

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

/** Descarga y decodifica un audio para un contexto que ya existe. */
export async function leerAudio(contexto: AudioContext, direccion: string): Promise<AudioBuffer> {
  const datos = await descargar(direccion);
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

async function descargar(direccion: string): Promise<ArrayBuffer> {
  try {
    const respuesta = await fetch(direccion);
    if (!respuesta.ok) throw new Error(`El servidor local ha respondido ${respuesta.status}.`);
    return await respuesta.arrayBuffer();
  } catch (fallo) {
    console.error(fallo);
    throw new ErrorPuente({
      codigo: "audio_no_disponible",
      mensaje: "No se ha podido cargar el audio de la canción.",
      solucion: "Inténtalo de nuevo. Si se repite, reinicia la aplicación.",
    });
  }
}
