// Archivo generado. No editar a mano.
// Se crea con: uv run python -m tubos.contratos.generar

export type Respuesta<T> =
  | { ok: true; datos: T; error: null }
  | { ok: false; datos: null; error: ErrorApi };

export interface AudioGuardado {
  ruta: string;
  tamano: number;
}

export interface AudioImportado {
  nombre: string;
  audio: string;
  duracion: number;
  sha256: string;
}

export interface AudioLento {
  audio: string;
  duracion: number;
  semitonos: number;
  variante: VarianteTransporte;
  velocidad: number;
}

export interface AudioTransportado {
  audio: string;
  duracion: number;
  semitonos: number;
  variante: VarianteTransporte;
}

export interface CodificacionIniciada {
  job_id: string;
  direccion: string;
}

export interface Compas {
  t: number;
  numero: number;
}

export interface Destino {
  id: string;
  ruta: string;
}

export interface EleccionDestino {
  destino: Destino | null;
}

export interface ErrorApi {
  codigo: string;
  mensaje: string;
  solucion: string;
}

export interface Escena {
  titulo: string;
  duracion: number;
  tubos: Array<Tubo>;
  golpes: Array<Golpe>;
  pulsos: Array<Pulso>;
  compases: Array<Compas>;
}

export interface EstadoAplicacion {
  version: string;
  sistema: string;
}

export type EstadoTrabajo = "pendiente" | "en_curso" | "completado" | "cancelado" | "error";

export interface Golpe {
  t: number;
  midi: number;
}

export interface ImportacionIniciada {
  job_id: string | null;
}

export interface Nota {
  tick: number;
  duracion: number;
  midi: number;
}

export interface Onda {
  direccion: string;
  tramos_por_segundo: number;
}

export interface Partitura {
  ritmo: Ritmo | null;
  notas: Array<Nota>;
}

export interface ProgramaExterno {
  nombre: string;
  version: string;
}

export interface Proyecto {
  cancion: AudioImportado;
  onda: Onda;
  partitura: Partitura;
  escena: Escena;
}

export interface Pulso {
  t: number;
  numero: number;
}

export interface RecepcionVideo {
  id: string;
  direccion: string;
}

export interface ResultadoComprobacion {
  programas: Array<ProgramaExterno>;
}

export interface Ritmo {
  negras_por_minuto: number;
  numerador: number;
  denominador: number;
  compas_1: number;
  margen: number;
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

export interface Tubo {
  midi: number;
  nombre: string;
  color: string;
  longitud: number;
}

export type VarianteTransporte = "r2" | "r3" | "r3_formantes";

export interface VideoGuardado {
  ruta: string;
  tamano: number;
}

export interface VideoRecibido {
  id: string;
  direccion: string;
  tamano: number;
}

export interface ApiPuente {
  abrir_recepcion_video(): Promise<Respuesta<RecepcionVideo>>;
  ajustar_tempo(ritmo: Ritmo, otro_compas: number): Promise<Respuesta<Ritmo>>;
  cancelar_trabajo(job_id: string): Promise<Respuesta<Trabajo>>;
  codificar_video(ancho: number, alto: number, fps: number, fotogramas: number): Promise<Respuesta<CodificacionIniciada>>;
  componer_escena(titulo: string, duracion: number, partitura: Partitura, semitonos: number): Promise<Respuesta<Escena>>;
  comprobar_programas(): Promise<Respuesta<TrabajoIniciado>>;
  consultar_trabajo(job_id: string): Promise<Respuesta<Trabajo>>;
  elegir_destino(titulo: string): Promise<Respuesta<EleccionDestino>>;
  elegir_destino_audio(titulo: string): Promise<Respuesta<EleccionDestino>>;
  estado_aplicacion(): Promise<Respuesta<EstadoAplicacion>>;
  guardar_audio(audio: string, destino: string): Promise<Respuesta<TrabajoIniciado>>;
  importar_cancion(): Promise<Respuesta<ImportacionIniciada>>;
  preparar_demostracion(): Promise<Respuesta<TrabajoIniciado>>;
  ralentizar_cancion(audio: string, semitonos: number, variante: string, velocidad: number): Promise<Respuesta<TrabajoIniciado>>;
  transportar_cancion(audio: string, semitonos: number, variante: string): Promise<Respuesta<TrabajoIniciado>>;
  unir_video(video: string, tamano: number, audio: string, anticipacion: number, duracion: number, destino: string): Promise<Respuesta<TrabajoIniciado>>;
}
