/**
 * Hace sonar una lista de sonidos encima de la canción: los clics del metrónomo o las notas.
 *
 * Se programan con el reloj del AudioContext, igual que la canción, así que no dependen de
 * lo puntual que sea la página. Solo se programan los de los próximos segundos.
 */

import type { Recorrido } from "./recorrido";

/** Segundos que se programan por adelantado. Una ventana tapada se atiende cada segundo. */
export const HORIZONTE = 2.5;
export const INTERVALO = 500;
/** Lo que tarda en apagarse lo que suena al callar, para que no haya un chasquido. */
const FUNDIDO = 0.01;

/** Programa un sonido en ese momento del reloj y da la fuente, ya conectada y en marcha. */
export type Sonar<E> = (
  evento: E,
  cuando: number,
  salida: AudioNode,
  velocidad: number,
) => AudioBufferSourceNode;

export class Programador<E extends { t: number }> {
  readonly #contexto: AudioContext;
  readonly #destino: AudioNode;
  readonly #sonar: Sonar<E>;
  #eventos: readonly E[] = [];
  /** Nula si no suena nada. */
  #marcha: { recorrido: Recorrido; salida: GainNode } | null = null;
  /** Hasta qué momento del reloj están ya programados. */
  #hasta = 0;
  #pendientes = new Map<AudioBufferSourceNode, number>();
  #intervalo: ReturnType<typeof setInterval> | undefined;

  constructor(contexto: AudioContext, destino: AudioNode, sonar: Sonar<E>) {
    this.#contexto = contexto;
    this.#destino = destino;
    this.#sonar = sonar;
  }

  /** Cambia la lista, también en marcha. Lo que ya está sonando no se corta. */
  poner(eventos: readonly E[]): void {
    this.#eventos = eventos;
    if (!this.#marcha) return;
    const ahora = this.#contexto.currentTime;
    for (const [fuente, cuando] of this.#pendientes) {
      if (cuando < ahora) continue;
      fuente.stop();
      this.#pendientes.delete(fuente);
    }
    this.#hasta = Math.max(this.#marcha.recorrido.comienzo, ahora);
    this.#programar();
  }

  empezar(recorrido: Recorrido): void {
    this.callar();
    const salida = this.#contexto.createGain();
    salida.connect(this.#destino);
    this.#marcha = { recorrido, salida };
    this.#hasta = recorrido.comienzo;
    this.#programar();
    this.#intervalo = setInterval(() => this.#programar(), INTERVALO);
  }

  callar(): void {
    clearInterval(this.#intervalo);
    if (!this.#marcha) return;
    const { gain } = this.#marcha.salida;
    const ahora = this.#contexto.currentTime;
    gain.setValueAtTime(1, ahora);
    gain.linearRampToValueAtTime(0, ahora + FUNDIDO);
    for (const fuente of this.#pendientes.keys()) fuente.stop(ahora + FUNDIDO);
    this.#pendientes.clear();
    this.#marcha = null;
  }

  #programar(): void {
    const { recorrido, salida } = this.#marcha!;
    const hasta = this.#contexto.currentTime + HORIZONTE;
    if (hasta <= this.#hasta) return;
    for (const evento of this.#eventos) {
      for (const cuando of recorrido.momentos(evento.t, this.#hasta, hasta)) {
        const fuente = this.#sonar(evento, cuando, salida, recorrido.velocidad);
        fuente.onended = () => this.#pendientes.delete(fuente);
        this.#pendientes.set(fuente, cuando);
      }
    }
    this.#hasta = hasta;
  }
}
