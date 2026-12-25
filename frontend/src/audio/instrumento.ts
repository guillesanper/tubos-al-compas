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
/** Deja sitio para la canción y para un acorde. */
const VOLUMEN = 0.3;
/** Volumen y segundos de caída de cada armónico, empezando por el fundamental. */
const ARMONICOS = [
  [1, 0.6],
  [0.4, 0.3],
  [0.2, 0.16],
  [0.08, 0.09],
] as const;

export function crearInstrumento(contexto: AudioContext): Programador<NotaSonora> {
  const sonidos = new Map<number, AudioBuffer>();
  return new Programador(contexto, ({ midi, duracion }, cuando, salida) => {
    const sonido = sonidos.get(midi) ?? crearSonido(contexto, midi);
    sonidos.set(midi, sonido);
    const fuente = contexto.createBufferSource();
    const volumen = contexto.createGain();
    fuente.buffer = sonido;
    fuente.connect(volumen).connect(salida);
    fuente.start(cuando);
    const fin = cuando + Math.min(MAXIMO, Math.max(BAJADA, duracion));
    volumen.gain.setValueAtTime(1, fin - BAJADA);
    volumen.gain.linearRampToValueAtTime(0, fin);
    fuente.stop(fin);
    return fuente;
  });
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
