import type { ErrorApi } from "./contratos";
import { descargar } from "./descargar";

const NO_SE_PUEDE: ErrorApi = {
  codigo: "imagen_no_disponible",
  mensaje: "No se ha podido cargar la imagen de fondo.",
  solucion: "Vuelve a elegirla. Si se repite, reinicia la aplicación.",
};

/** Descarga la imagen, ya preparada por Python, y la deja decodificada. */
export const leerImagen = (direccion: string): Promise<ImageBitmap> =>
  descargar(
    direccion,
    async (respuesta) => createImageBitmap(await respuesta.blob()),
    NO_SE_PUEDE,
  );
