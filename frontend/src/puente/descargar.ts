import type { ErrorApi } from "./contratos";
import { ErrorPuente } from "./puente";

/** Descarga un archivo del servidor local. Si no llega entero, falla con `explicacion`. */
export async function descargar<T>(
  direccion: string,
  leer: (respuesta: Response) => Promise<T>,
  explicacion: ErrorApi,
): Promise<T> {
  try {
    const respuesta = await fetch(direccion);
    if (!respuesta.ok) throw new Error(`El servidor local ha respondido ${respuesta.status}.`);
    return await leer(respuesta);
  } catch (fallo) {
    console.error(fallo);
    throw new ErrorPuente(explicacion);
  }
}
