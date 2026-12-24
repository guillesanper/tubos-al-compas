// Archivo generado. No editar a mano.
// Se crea con: uv run python -m tubos.contratos.generar

export type Respuesta<T> =
  | { ok: true; datos: T; error: null }
  | { ok: false; datos: null; error: ErrorApi };

export interface ErrorApi {
  codigo: string;
  mensaje: string;
  solucion: string;
}

export interface EstadoAplicacion {
  version: string;
  sistema: string;
}

export type EstadoTrabajo = "pendiente" | "en_curso" | "completado" | "cancelado" | "error";

export interface ProgramaExterno {
  nombre: string;
  version: string;
}

export interface ResultadoComprobacion {
  programas: Array<ProgramaExterno>;
}

export interface Trabajo {
  job_id: string;
  tipo: string;
  estado: EstadoTrabajo;
  progreso: number;
  mensaje: string;
  resultado: unknown;
  error: ErrorApi | null;
}

export interface TrabajoIniciado {
  job_id: string;
}

export interface ApiPuente {
  cancelar_trabajo(job_id: string): Promise<Respuesta<Trabajo>>;
  comprobar_programas(): Promise<Respuesta<TrabajoIniciado>>;
  consultar_trabajo(job_id: string): Promise<Respuesta<Trabajo>>;
  estado_aplicacion(): Promise<Respuesta<EstadoAplicacion>>;
}
