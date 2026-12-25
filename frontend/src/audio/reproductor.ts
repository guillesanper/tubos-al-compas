/**
 * Reproduce el audio de una canción y dice qué instante se está oyendo.
 *
 * Puede tener dos versiones, la original y la transportada, que duran lo mismo. Al pasar de
 * una a otra, la nueva entra justo por donde va la anterior y se cruzan en un momento.
 *
 * El único reloj es el del AudioContext. Los instantes `t` son los de la escena,
 * en segundos: pueden ser negativos, y entonces hay silencio hasta `t = 0`.
 */

import type { Pulso } from "../puente/contratos";
import { crearInstrumento, type NotaSonora } from "./instrumento";
import { crearMetronomo } from "./metronomo";
import type { Programador } from "./programador";

/** Margen, en segundos, para que el audio esté programado antes de sonar. */
export const MARGEN = 0.05;

/** Subida y bajada de volumen que evita un chasquido al cortar, en segundos. */
export const FUNDIDO = 0.01;

export type Version = "original" | "transportada";

interface Sonando {
  fuente: AudioBufferSourceNode;
  volumen: GainNode;
}

export class Reproductor {
  readonly #contexto: AudioContext;
  readonly #metronomo: Programador<Pulso>;
  readonly #notas: Programador<NotaSonora>;
  /** El volumen de la canción, sea cual sea la versión. */
  readonly #cancion: GainNode;
  readonly #audios: Record<Version, AudioBuffer | null>;
  #version: Version = "original";
  #sonando: Sonando | null = null;
  /** Momento del reloj del AudioContext que corresponde a `t = 0`. */
  #origen = 0;
  /** Instante de la escena en el que se empezó a reproducir. */
  #desde = 0;

  constructor(contexto: AudioContext, original: AudioBuffer) {
    this.#contexto = contexto;
    this.#metronomo = crearMetronomo(contexto);
    this.#notas = crearInstrumento(contexto);
    this.#cancion = contexto.createGain();
    this.#cancion.connect(contexto.destination);
    this.#audios = { original, transportada: null };
  }

  get contexto(): AudioContext {
    return this.#contexto;
  }

  /** Cambia el audio transportado y pasa a oírlo. Con `null`, vuelve al original. */
  ponerTransportada(audio: AudioBuffer | null): void {
    this.#audios.transportada = audio;
    this.#cambiar(audio ? "transportada" : "original");
  }

  /** Los que marca el metrónomo. Sin ninguno, está callado. */
  ponerPulsos(pulsos: readonly Pulso[]): void {
    this.#metronomo.poner(pulsos);
  }

  /** Las que suenan encima de la canción. */
  ponerNotas(notas: readonly NotaSonora[]): void {
    this.#notas.poner(notas);
  }

  /** Quita o devuelve el sonido de la canción, que sigue avanzando. */
  oirCancion(seOye: boolean): void {
    const { gain } = this.#cancion;
    const ahora = this.#contexto.currentTime;
    gain.cancelScheduledValues(ahora);
    gain.setValueAtTime(gain.value, ahora);
    gain.linearRampToValueAtTime(seOye ? 1 : 0, ahora + FUNDIDO);
  }

  /** Cambia de una versión a otra sin moverse del instante que está sonando. */
  escuchar(version: Version): void {
    if (version !== this.#version && this.#audios[version]) this.#cambiar(version);
  }

  /** Empieza en el instante `desde` y corta lo que estuviera sonando. */
  reproducir(desde: number): void {
    this.callar();
    // Con el contexto en espera el reloj no avanza: se puede programar ya.
    if (this.#contexto.state !== "running") this.#contexto.resume().catch(console.error);
    const comienzo = this.#contexto.currentTime + MARGEN;
    this.#desde = desde;
    this.#origen = comienzo - desde;
    this.#empezar(comienzo);
    this.#metronomo.empezar(this.#origen, desde);
    this.#notas.empezar(this.#origen, desde);
  }

  callar(): void {
    this.#metronomo.callar();
    this.#notas.callar();
    this.#terminar(this.#contexto.currentTime);
  }

  /**
   * Instante de la escena que se oye ahora. `latencia` son los segundos que el
   * sonido tarda de más en llegar, aparte de lo que ya declara el sistema.
   *
   * Hasta que sale el primer sonido se queda en el instante de partida.
   */
  posicion(latencia: number): number {
    if (!this.#sonando) throw new Error("No hay nada sonando.");
    return Math.max(this.#desde, momentoQueSuena(this.#contexto) - this.#origen - latencia);
  }

  async cerrar(): Promise<void> {
    this.callar();
    await this.#contexto.close();
  }

  #cambiar(version: Version): void {
    this.#version = version;
    if (!this.#sonando) return;
    // Si se acaba de pulsar «Reproducir», la anterior aún no ha empezado.
    const cruce = Math.max(this.#contexto.currentTime + MARGEN, this.#origen + this.#desde);
    this.#terminar(cruce);
    this.#empezar(cruce);
  }

  #empezar(cuando: number): void {
    const contexto = this.#contexto;
    const t = cuando - this.#origen;
    const fuente = contexto.createBufferSource();
    const volumen = contexto.createGain();
    fuente.buffer = this.#audios[this.#version];
    fuente.connect(volumen).connect(this.#cancion);
    if (t > 0) {
      volumen.gain.setValueAtTime(0, cuando);
      volumen.gain.linearRampToValueAtTime(1, cuando + FUNDIDO);
    }
    fuente.start(cuando + Math.max(0, -t), Math.max(0, t));
    this.#sonando = { fuente, volumen };
  }

  #terminar(cuando: number): void {
    if (!this.#sonando) return;
    const { fuente, volumen } = this.#sonando;
    // Si se corta ahora mismo, puede estar todavía subiendo.
    const actual = cuando > this.#contexto.currentTime ? 1 : volumen.gain.value;
    volumen.gain.cancelScheduledValues(cuando);
    volumen.gain.setValueAtTime(actual, cuando);
    volumen.gain.linearRampToValueAtTime(0, cuando + FUNDIDO);
    fuente.stop(cuando + FUNDIDO);
    this.#sonando = null;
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
