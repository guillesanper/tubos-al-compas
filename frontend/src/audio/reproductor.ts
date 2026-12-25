/**
 * Reproduce el audio de una canción y dice qué instante se está oyendo.
 *
 * El único reloj es el del AudioContext. Los instantes `t` son los de la escena,
 * en segundos: pueden ser negativos, y entonces hay silencio hasta `t = 0`.
 */

/** Margen, en segundos, para que el audio esté programado antes de sonar. */
export const MARGEN = 0.05;

/** Subida y bajada de volumen que evita un chasquido al cortar, en segundos. */
export const FUNDIDO = 0.01;

interface Sonando {
  fuente: AudioBufferSourceNode;
  volumen: GainNode;
  /** Instante de la escena en el que empezó. */
  desde: number;
  /** Momento del reloj del AudioContext que corresponde a `t = 0`. */
  origen: number;
}

export class Reproductor {
  readonly #contexto: AudioContext;
  readonly #audio: AudioBuffer;
  #sonando: Sonando | null = null;

  constructor(contexto: AudioContext, audio: AudioBuffer) {
    this.#contexto = contexto;
    this.#audio = audio;
  }

  /** Empieza en el instante `desde` y corta lo que estuviera sonando. */
  reproducir(desde: number): void {
    this.callar();
    const contexto = this.#contexto;
    // Con el contexto en espera el reloj no avanza: se puede programar ya.
    if (contexto.state !== "running") contexto.resume().catch(console.error);

    const comienzo = contexto.currentTime + MARGEN;
    const fuente = contexto.createBufferSource();
    const volumen = contexto.createGain();
    fuente.buffer = this.#audio;
    fuente.connect(volumen).connect(contexto.destination);
    if (desde > 0) {
      volumen.gain.setValueAtTime(0, comienzo);
      volumen.gain.linearRampToValueAtTime(1, comienzo + FUNDIDO);
    }
    fuente.start(comienzo + Math.max(0, -desde), Math.max(0, desde));
    this.#sonando = { fuente, volumen, desde, origen: comienzo - desde };
  }

  callar(): void {
    if (!this.#sonando) return;
    const { fuente, volumen } = this.#sonando;
    const ahora = this.#contexto.currentTime;
    volumen.gain.cancelScheduledValues(ahora);
    volumen.gain.setValueAtTime(volumen.gain.value, ahora);
    volumen.gain.linearRampToValueAtTime(0, ahora + FUNDIDO);
    fuente.stop(ahora + FUNDIDO);
    this.#sonando = null;
  }

  /**
   * Instante de la escena que se oye ahora. `latencia` son los segundos que el
   * sonido tarda de más en llegar, aparte de lo que ya declara el sistema.
   *
   * Hasta que sale el primer sonido se queda en el instante de partida.
   */
  posicion(latencia: number): number {
    if (!this.#sonando) throw new Error("No hay nada sonando.");
    const { desde, origen } = this.#sonando;
    return Math.max(desde, momentoQueSuena(this.#contexto) - origen - latencia);
  }
}

/**
 * Momento del reloj del AudioContext que sale ahora por los altavoces.
 *
 * `currentTime` va por delante y avanza a saltos, uno por cada bloque de audio.
 * `getOutputTimestamp` da la salida real y cuándo se midió.
 */
export function momentoQueSuena(contexto: AudioContext): number {
  const { contextTime = 0, performanceTime = 0 } = contexto.getOutputTimestamp();
  // Recién arrancado todavía no hay medida.
  if (performanceTime <= 0) return contexto.currentTime - (contexto.outputLatency || 0);
  const medido = contextTime + (performance.now() - performanceTime) / 1000;
  return Math.min(medido, contexto.currentTime);
}
