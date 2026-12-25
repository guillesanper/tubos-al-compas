/**
 * Hace sonar un clic en cada pulso, encima de la canción.
 *
 * Los clics se programan con el reloj del AudioContext, igual que la canción, así que no
 * dependen de lo puntual que sea la página. Solo se programan los próximos segundos.
 */

import type { Pulso } from "../puente/contratos";

/** Segundos que se programan por adelantado. Una ventana tapada se atiende cada segundo. */
const HORIZONTE = 2.5;
const INTERVALO = 500;
const DURACION = 0.04;
const VOLUMEN = 0.6;

export class Metronomo {
  readonly #contexto: AudioContext;
  #clics: { primero: AudioBuffer; otro: AudioBuffer } | null = null;
  #pulsos: readonly Pulso[] = [];
  /** Momento del reloj que corresponde a `t = 0`. Nulo si no suena nada. */
  #origen: number | null = null;
  /** Hasta qué instante de la canción están ya programados. */
  #hasta = 0;
  #pendientes = new Set<AudioBufferSourceNode>();
  #intervalo: ReturnType<typeof setInterval> | undefined;

  constructor(contexto: AudioContext) {
    this.#contexto = contexto;
  }

  /** Cambia los pulsos, también en marcha. Sin ninguno, se calla. */
  poner(pulsos: readonly Pulso[]): void {
    this.#pulsos = pulsos;
    if (this.#origen === null) return;
    this.#quitarPendientes();
    this.#hasta = this.#contexto.currentTime - this.#origen;
    this.#programar();
  }

  empezar(origen: number, desde: number): void {
    this.callar();
    this.#origen = origen;
    this.#hasta = desde;
    this.#programar();
    this.#intervalo = setInterval(() => this.#programar(), INTERVALO);
  }

  callar(): void {
    clearInterval(this.#intervalo);
    this.#origen = null;
    this.#quitarPendientes();
  }

  #quitarPendientes(): void {
    for (const fuente of this.#pendientes) fuente.stop();
    this.#pendientes.clear();
  }

  #programar(): void {
    const contexto = this.#contexto;
    const origen = this.#origen!;
    const hasta = contexto.currentTime + HORIZONTE - origen;
    for (const { t, numero } of this.#pulsos) {
      if (t < this.#hasta || t >= hasta) continue;
      this.#clics ??= { primero: crearClic(contexto, 1760), otro: crearClic(contexto, 1175) };
      const fuente = contexto.createBufferSource();
      fuente.buffer = numero === 1 ? this.#clics.primero : this.#clics.otro;
      fuente.connect(contexto.destination);
      fuente.onended = () => this.#pendientes.delete(fuente);
      fuente.start(origen + t);
      this.#pendientes.add(fuente);
    }
    this.#hasta = Math.max(this.#hasta, hasta);
  }
}

/** Una nota muy corta, con el ataque en la primera muestra. */
function crearClic(contexto: AudioContext, frecuencia: number): AudioBuffer {
  const { sampleRate } = contexto;
  const clic = contexto.createBuffer(1, Math.round(DURACION * sampleRate), sampleRate);
  clic.getChannelData(0).forEach((_, i, muestras) => {
    const t = i / sampleRate;
    const apagado = Math.exp(-t * 120) * (1 - i / muestras.length);
    muestras[i] = VOLUMEN * apagado * Math.cos(2 * Math.PI * frecuencia * t);
  });
  return clic;
}
