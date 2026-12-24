/** Worker de la exportación. Atiende un solo encargo; se cancela terminándolo. */

import { ErrorPuente } from "../puente/puente";
import { crearVideo } from "./crear";
import { enviarFotogramas } from "./fotogramas";
import { cargarLetra } from "./letra";
import type { Encargo, Mensaje } from "./mensajes";

// Los tipos del DOM y los de los workers no se pueden cargar a la vez.
const trabajador = self as unknown as {
  fonts: FontFaceSet;
  postMessage(mensaje: Mensaje): void;
  onmessage: ((evento: MessageEvent<Encargo>) => void) | null;
};

trabajador.onmessage = async ({ data: encargo }) => {
  try {
    await cargarLetra(trabajador.fonts);
    const crear = encargo.via === "webcodecs" ? crearVideo : enviarFotogramas;
    const video = await crear(encargo, (hechos, total) =>
      trabajador.postMessage({ tipo: "avance", hechos, total }),
    );
    trabajador.postMessage({ tipo: "terminado", video });
  } catch (fallo) {
    console.error(fallo);
    trabajador.postMessage({ tipo: "error", error: explicar(fallo) });
  }
};

function explicar(fallo: unknown) {
  if (fallo instanceof ErrorPuente) return fallo.detalle;
  return {
    codigo: "exportacion_fallida",
    mensaje: "No se ha podido crear el vídeo.",
    solucion: "Vuelve a intentarlo. Si se repite, prueba con 720p a 30 fotogramas por segundo.",
  };
}
