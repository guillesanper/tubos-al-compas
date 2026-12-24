import type { ApiPuente, ErrorApi, Respuesta, Trabajo } from "./contratos";

declare global {
  interface Window {
    pywebview?: { api?: Partial<ApiPuente> };
  }
}

/** Error del backend, con la explicación y la solución para el usuario. */
export class ErrorPuente extends Error {
  readonly detalle: ErrorApi;

  constructor(detalle: ErrorApi) {
    super(detalle.mensaje);
    this.detalle = detalle;
  }
}

const SIN_CONEXION: ErrorApi = {
  codigo: "sin_conexion",
  mensaje: "La interfaz no puede comunicarse con la aplicación.",
  solucion: "Cierra la ventana y vuelve a abrir Tubos al compás.",
};

const INTERVALO_CONSULTA = 150;

export function comoErrorApi(fallo: unknown): ErrorApi {
  if (fallo instanceof ErrorPuente) return fallo.detalle;
  console.error(fallo);
  return SIN_CONEXION;
}

/** Espera a que pywebview publique sus funciones en la página. */
export function obtenerApi(espera = 10_000): Promise<ApiPuente> {
  const lista = () => {
    const api = window.pywebview?.api;
    return api?.estado_aplicacion ? (api as ApiPuente) : undefined;
  };
  const api = lista();
  if (api) return Promise.resolve(api);
  return new Promise((resolver, rechazar) => {
    const terminar = () => {
      clearTimeout(limite);
      window.removeEventListener("pywebviewready", terminar);
      const publicada = lista();
      if (publicada) resolver(publicada);
      else rechazar(new ErrorPuente(SIN_CONEXION));
    };
    const limite = setTimeout(terminar, espera);
    window.addEventListener("pywebviewready", terminar);
  });
}

/** Llama al backend y convierte los errores previstos en excepciones. */
export async function llamar<T>(
  peticion: (api: ApiPuente) => Promise<Respuesta<T>>,
): Promise<T> {
  const respuesta = await peticion(await obtenerApi());
  if (!respuesta.ok) throw new ErrorPuente(respuesta.error);
  return respuesta.datos;
}

/** Consulta un trabajo hasta que termina y avisa de cada cambio. */
export async function seguirTrabajo(
  jobId: string,
  alCambiar: (trabajo: Trabajo) => void,
): Promise<Trabajo> {
  for (;;) {
    const trabajo = await llamar((api) => api.consultar_trabajo(jobId));
    alCambiar(trabajo);
    if (trabajo.estado !== "pendiente" && trabajo.estado !== "en_curso") return trabajo;
    await new Promise((seguir) => setTimeout(seguir, INTERVALO_CONSULTA));
  }
}
