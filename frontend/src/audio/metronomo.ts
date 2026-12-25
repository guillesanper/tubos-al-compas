/** Los clics del metrónomo: más agudo el del primer pulso de cada compás. */

import type { Pulso } from "../puente/contratos";
import { Programador } from "./programador";

const DURACION = 0.04;
const VOLUMEN = 0.6;

export function crearMetronomo(contexto: AudioContext): Programador<Pulso> {
  let clics: { primero: AudioBuffer; otro: AudioBuffer } | null = null;
  return new Programador(contexto, contexto.destination, ({ numero }, cuando, salida) => {
    clics ??= { primero: crearClic(contexto, 1760), otro: crearClic(contexto, 1175) };
    const fuente = contexto.createBufferSource();
    fuente.buffer = numero === 1 ? clics.primero : clics.otro;
    fuente.connect(salida);
    fuente.start(cuando);
    return fuente;
  });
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
