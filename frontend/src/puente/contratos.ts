// Archivo generado. No editar a mano.
// Se crea con: uv run python -m tubos.contratos.generar

export type Respuesta<T> =
  | { ok: true; datos: T; error: null }
  | { ok: false; datos: null; error: ErrorApi };

export interface AjustesProyecto {
  anticipacion: number;
  fondo: FondoVideo;
}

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

export interface BusquedaCopia {
  copia: CopiaEncontrada | null;
}

export interface CancionElegida {
  id: string;
  nombre: string;
  archivo: string;
}

export interface CodificacionIniciada {
  job_id: string;
  direccion: string;
}

export interface Compas {
  t: number;
  numero: number;
}

export interface CompasElegido {
  numerador: number;
  denominador: number;
}

export interface ContenidoProyecto {
  titulo: string;
  partitura: Partitura;
  tono: TonoProyecto | null;
  tubos: Array<TuboProyecto>;
  instrumento: Instrumento;
  ajustes: AjustesProyecto;
  imagen: ImagenProyecto | null;
}

export interface CopiaEncontrada {
  titulo: string;
  ruta: string | null;
  fecha: number;
}

export interface Destino {
  id: string;
  ruta: string;
}

export type Deteccion = "encontrado" | "variable" | "sin_pulso";

export interface EleccionCancion {
  cancion: CancionElegida | null;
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

export type FondoVideo = "oscuro" | "blanco";

export interface Golpe {
  t: number;
  midi: number;
}

export interface Hecho {
}

export interface ImagenFondo {
  id: string;
  nombre: string;
  direccion: string;
  animada: boolean;
}

export interface ImagenProyecto {
  id: string;
  nombre: string;
  velo: number;
}

export interface ImportacionIniciada {
  job_id: string | null;
}

export interface Instrumento {
  tubos: Array<number>;
}

export interface MidiGuardado {
  ruta: string;
  notas: number;
  fuera: number;
  compases_previos: number;
}

export interface MidiLeido {
  id: string;
  nombre: string;
  pistas: Array<PistaMidi>;
  maximo: number;
  tempos: number;
  compases: Array<string>;
}

export interface Nota {
  tick: number;
  duracion: number;
  midi: number;
}

export interface NotasMidi {
  notas: Array<Nota>;
  percusion: number;
  repetidas: number;
  sin_final: number;
  ajustadas: number;
}

export interface Onda {
  direccion: string;
  tramos_por_segundo: number;
}

export interface Partitura {
  ritmo: Ritmo | null;
  notas: Array<Nota>;
}

export interface PistaMidi {
  nombre: string;
  canal: number | null;
  notas: number;
  percusion: number;
  grave: number | null;
  agudo: number | null;
  cabe: boolean;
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
  deteccion: Deteccion | null;
}

export interface ProyectoAbierto {
  proyecto: Proyecto;
  contenido: ContenidoProyecto;
  transporte: AudioTransportado | null;
  imagen: ImagenFondo | null;
  aviso: ErrorApi | null;
  archivo: Destino | null;
}

export interface ProyectoGuardado {
  ruta: string;
  tamano: number;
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

export interface TonoProyecto {
  semitonos: number;
  variante: VarianteTransporte;
  se_oye: boolean;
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

export interface TuboProyecto {
  midi: number;
  nombre: string | null;
  color: string | null;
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
  abrir_proyecto(): Promise<Respuesta<ImportacionIniciada>>;
  abrir_recepcion_video(): Promise<Respuesta<RecepcionVideo>>;
  ajustar_tempo(ritmo: Ritmo, otro_compas: number): Promise<Respuesta<Ritmo>>;
  anunciar_cambios(sin_guardar: boolean): Promise<Respuesta<Hecho>>;
  buscar_copia(): Promise<Respuesta<BusquedaCopia>>;
  cancelar_trabajo(job_id: string): Promise<Respuesta<Trabajo>>;
  cerrar_ventana(): Promise<Respuesta<Hecho>>;
  codificar_video(ancho: number, alto: number, fps: number, fotogramas: number): Promise<Respuesta<CodificacionIniciada>>;
  componer_escena(titulo: string, duracion: number, partitura: Partitura, semitonos: number, instrumento: Instrumento): Promise<Respuesta<Escena>>;
  comprobar_programas(): Promise<Respuesta<TrabajoIniciado>>;
  consultar_trabajo(job_id: string): Promise<Respuesta<Trabajo>>;
  descartar_copia(): Promise<Respuesta<Hecho>>;
  elegir_archivo_proyecto(titulo: string): Promise<Respuesta<EleccionDestino>>;
  elegir_cancion(): Promise<Respuesta<EleccionCancion>>;
  elegir_destino(titulo: string): Promise<Respuesta<EleccionDestino>>;
  elegir_destino_audio(titulo: string): Promise<Respuesta<EleccionDestino>>;
  elegir_destino_midi(titulo: string): Promise<Respuesta<EleccionDestino>>;
  elegir_imagen(): Promise<Respuesta<ImportacionIniciada>>;
  estado_aplicacion(): Promise<Respuesta<EstadoAplicacion>>;
  exportar_midi(titulo: string, partitura: Partitura, semitonos: number, destino: string): Promise<Respuesta<MidiGuardado>>;
  guardar_audio(audio: string, destino: string): Promise<Respuesta<TrabajoIniciado>>;
  guardar_copia(audio: string, archivo: string, contenido: ContenidoProyecto): Promise<Respuesta<Hecho>>;
  guardar_proyecto(audio: string, archivo: string, contenido: ContenidoProyecto): Promise<Respuesta<TrabajoIniciado>>;
  importar_cancion(cancion: string, compas: CompasElegido): Promise<Respuesta<TrabajoIniciado>>;
  importar_midi(): Promise<Respuesta<ImportacionIniciada>>;
  leer_pista_midi(midi: string, pista: number): Promise<Respuesta<NotasMidi>>;
  preparar_demostracion(): Promise<Respuesta<TrabajoIniciado>>;
  ralentizar_cancion(audio: string, semitonos: number, variante: string, velocidad: number): Promise<Respuesta<TrabajoIniciado>>;
  recuperar_copia(): Promise<Respuesta<TrabajoIniciado>>;
  transportar_cancion(audio: string, semitonos: number, variante: string): Promise<Respuesta<TrabajoIniciado>>;
  unir_video(video: string, tamano: number, audio: string, anticipacion: number, duracion: number, destino: string): Promise<Respuesta<TrabajoIniciado>>;
}
