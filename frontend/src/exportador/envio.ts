import { ErrorPuente } from "../puente/puente";

export interface Trozo {
  data: Uint8Array<ArrayBuffer>;
  position: number;
}

/** El trozo se guarda en memoria antes de enviarse. El servidor admite hasta 16 MiB. */
export const TAMANO_TROZO = 1024 * 1024;

const DISCO_SIN_ESPACIO = 507;

/**
 * Envía el vídeo al servidor local mientras se crea, sin tenerlo entero en
 * memoria. Cada trozo espera al anterior, y eso frena al codificador si hace falta.
 * `alEnviar` recibe la posición en la que acaba cada trozo ya guardado y `enEspera`
 * es el número de trozos que puede haber sin guardar.
 */
export function crearEnvio(
  direccion: string,
  alEnviar: (fin: number) => void,
  enEspera = 1,
): WritableStream<Trozo> {
  return new WritableStream(
    {
      write: async ({ data, position }) => {
        await enviar(direccion, data, position);
        alEnviar(position + data.byteLength);
      },
    },
    { highWaterMark: enEspera },
  );
}

async function enviar(
  direccion: string,
  datos: Uint8Array<ArrayBuffer>,
  posicion: number,
): Promise<void> {
  let estado = 0;
  try {
    const respuesta = await fetch(direccion, {
      method: "PUT",
      headers: { "Content-Range": `bytes ${posicion}-${posicion + datos.byteLength - 1}/*` },
      body: datos,
    });
    if (respuesta.ok) return;
    estado = respuesta.status;
  } catch (fallo) {
    console.error(fallo);
  }
  if (estado === DISCO_SIN_ESPACIO) {
    throw new ErrorPuente({
      codigo: "video_sin_espacio",
      mensaje: "No se ha podido guardar el vídeo en el disco.",
      solucion: "Libera espacio en el disco y vuelve a exportarlo.",
    });
  }
  throw new ErrorPuente({
    codigo: "video_no_enviado",
    mensaje: "La aplicación no ha podido recibir el vídeo.",
    solucion: "Vuelve a exportarlo. Si se repite, reinicia la aplicación.",
  });
}

/** Borra en el servidor lo que haya llegado. */
export async function descartar(direccion: string): Promise<void> {
  try {
    const respuesta = await fetch(direccion, { method: "DELETE" });
    if (!respuesta.ok) throw new Error(`El servidor local ha respondido ${respuesta.status}.`);
  } catch (fallo) {
    // Lo que quede se borra al cerrar la aplicación.
    console.error(fallo);
  }
}
