/**
 * Reproduce la canción original o la transportada y cambia de una a otra sin moverse
 * del instante que está sonando.
 *
 * Las dos duran lo mismo y comparten el reloj del AudioContext: al cambiar, la nueva
 * entra justo por donde va la anterior y se cruzan en un momento.
 */

import { FUNDIDO, MARGEN, momentoQueSuena } from "./reproductor";

export type Version = "original" | "transportada";

interface Sonando {
  fuente: AudioBufferSourceNode;
  volumen: GainNode;
}

export class Comparador {
  readonly #contexto: AudioContext;
  readonly #audios: Record<Version, AudioBuffer | null>;
  #version: Version = "original";
  #sonando: Sonando | null = null;
  /** Momento del reloj que corresponde al segundo 0 de la canción. */
  #origen = 0;
  /** Instante de la canción en el que se empezó a reproducir. */
  #desde = 0;

  constructor(contexto: AudioContext, original: AudioBuffer) {
    this.#contexto = contexto;
    this.#audios = { original, transportada: null };
  }

  get contexto(): AudioContext {
    return this.#contexto;
  }

  get duracion(): number {
    return this.#audios.original!.duration;
  }

  /** Cambia el audio transportado y pasa a oírlo. Con `null`, vuelve al original. */
  ponerTransportada(audio: AudioBuffer | null): void {
    this.#audios.transportada = audio;
    this.#cambiar(audio ? "transportada" : "original");
  }

  escuchar(version: Version): void {
    if (version !== this.#version && this.#audios[version]) this.#cambiar(version);
  }

  reproducir(desde: number): void {
    this.callar();
    if (this.#contexto.state !== "running") this.#contexto.resume().catch(console.error);
    const comienzo = this.#contexto.currentTime + MARGEN;
    this.#desde = desde;
    this.#origen = comienzo - desde;
    this.#empezar(comienzo);
  }

  callar(): void {
    this.#terminar(this.#contexto.currentTime);
  }

  /** Instante de la canción que se oye ahora. */
  posicion(): number {
    const t = momentoQueSuena(this.#contexto) - this.#origen;
    return Math.min(this.duracion, Math.max(this.#desde, t));
  }

  async cerrar(): Promise<void> {
    this.callar();
    await this.#contexto.close();
  }

  #cambiar(version: Version): void {
    this.#version = version;
    if (!this.#sonando) return;
    const { currentTime } = this.#contexto;
    // Si se acaba de pulsar «Reproducir», la anterior aún no ha empezado.
    const cruce = Math.max(currentTime + MARGEN, this.#origen + this.#desde);
    this.#terminar(cruce);
    this.#empezar(cruce);
  }

  #empezar(cuando: number): void {
    const fuente = this.#contexto.createBufferSource();
    const volumen = this.#contexto.createGain();
    fuente.buffer = this.#audios[this.#version];
    fuente.connect(volumen).connect(this.#contexto.destination);
    volumen.gain.setValueAtTime(0, cuando);
    volumen.gain.linearRampToValueAtTime(1, cuando + FUNDIDO);
    fuente.start(cuando, cuando - this.#origen);
    this.#sonando = { fuente, volumen };
  }

  #terminar(cuando: number): void {
    if (!this.#sonando) return;
    const { fuente, volumen } = this.#sonando;
    volumen.gain.cancelScheduledValues(cuando);
    volumen.gain.setValueAtTime(1, cuando);
    volumen.gain.linearRampToValueAtTime(0, cuando + FUNDIDO);
    fuente.stop(cuando + FUNDIDO);
    this.#sonando = null;
  }
}
