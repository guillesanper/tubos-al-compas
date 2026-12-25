/** El sonido de las notas del piano roll: percutido y corto, como el de un tubo. */

import { Programador } from "./programador";

/** Una nota tal como suena, en segundos de la canción. */
export interface NotaSonora {
  t: number;
  duracion: number;
  midi: number;
}

/** Lo que dura la nota más larga. Para entonces ya se ha apagado. */
const MAXIMO = 2.5;
const SUBIDA = 0.002;
const BAJADA = 0.02;
/** Al máximo. Lo normal es oírlas más bajas, para que quepan con la canción. */
const VOLUMEN = 0.5;
/** Volumen y segundos de caída de cada armónico, empezando por el fundamental. */
const ARMONICOS = [
  [1, 0.6],
  [0.4, 0.3],
  [0.2, 0.16],
  [0.08, 0.09],
] as const;

/** Lo que suena una tecla o una nota al ponerla, en segundos. */
const DE_MUESTRA = 1;

export class Instrumento {
  readonly #contexto: AudioContext;
  readonly #destino: AudioNode;
  readonly #sonidos = new Map<number, AudioBuffer>();
  readonly #notas: Programador<NotaSonora>;
  #muestra: GainNode | null = null;

  constructor(contexto: AudioContext, destino: AudioNode) {
    this.#contexto = contexto;
    this.#destino = destino;
    this.#notas = new Programador(contexto, destino, ({ midi, duracion }, ...donde) => {
      const [cuando, salida, velocidad] = donde;
      return this.#sonar(midi, cuando, duracion / velocidad, salida);
    });
  }

  /** Las que suenan encima de la canción. */
  get notas(): Programador<NotaSonora> {
    return this.#notas;
  }

  /** Suena ya. Con `sola`, corta la anterior; si no, se pueden oír varias a la vez. */
  tocar(midi: number, sola: boolean): void {
    const contexto = this.#contexto;
    const ahora = contexto.currentTime;
    if (!sola) {
      this.#sonar(midi, ahora, DE_MUESTRA, this.#destino);
      return;
    }
    this.#muestra?.gain.setValueAtTime(1, ahora);
    this.#muestra?.gain.linearRampToValueAtTime(0, ahora + BAJADA);
    this.#muestra = contexto.createGain();
    this.#muestra.connect(this.#destino);
    this.#sonar(midi, ahora, DE_MUESTRA, this.#muestra);
  }

  /** Crea los sonidos antes de que hagan falta: calcular uno tarda, y retrasaría la tecla. */
  preparar(alturas: Iterable<number>): void {
    const [midi, ...resto] = [...alturas].filter((altura) => !this.#sonidos.has(altura));
    if (midi === undefined) return;
    this.#buscar(midi);
    // De uno en uno, para no detener la imagen.
    setTimeout(() => this.preparar(resto));
  }

  #buscar(midi: number): AudioBuffer {
    const sonido = this.#sonidos.get(midi) ?? crearSonido(this.#contexto, midi);
    this.#sonidos.set(midi, sonido);
    return sonido;
  }

  #sonar(midi: number, cuando: number, duracion: number, salida: AudioNode): AudioBufferSourceNode {
    const contexto = this.#contexto;
    const fuente = contexto.createBufferSource();
    const volumen = contexto.createGain();
    fuente.buffer = this.#buscar(midi);
    fuente.connect(volumen).connect(salida);
    fuente.start(cuando);
    const fin = cuando + Math.min(MAXIMO, Math.max(BAJADA, duracion));
    volumen.gain.setValueAtTime(1, fin - BAJADA);
    volumen.gain.linearRampToValueAtTime(0, fin);
    fuente.stop(fin);
    return fuente;
  }
}

export function crearSonido(contexto: AudioContext, midi: number): AudioBuffer {
  const { sampleRate } = contexto;
  const frecuencia = 440 * 2 ** ((midi - 69) / 12);
  const sonido = contexto.createBuffer(1, Math.round(MAXIMO * sampleRate), sampleRate);
  const muestras = sonido.getChannelData(0);
  ARMONICOS.forEach(([volumen, caida], n) => {
    const propia = frecuencia * (n + 1);
    if (propia >= sampleRate / 2) return;
    for (let i = 0; i < muestras.length; i++) {
      const t = i / sampleRate;
      const forma = Math.min(1, t / SUBIDA) * Math.exp(-t / caida);
      muestras[i]! += VOLUMEN * volumen * forma * Math.sin(2 * Math.PI * propia * t);
    }
  });
  return sonido;
}
