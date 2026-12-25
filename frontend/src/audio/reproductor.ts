/**
 * Reproduce el audio de una canción y dice qué instante se está oyendo.
 *
 * Puede tener dos versiones, la original y la transportada, que duran lo mismo. Al pasar de
 * una a otra, la nueva entra justo por donde va la anterior y se cruzan en un momento.
 * Encima suenan el metrónomo y las notas escritas. También puede ir más despacio, con un
 * audio ya preparado, y repetir un trozo.
 *
 * El único reloj es el del AudioContext. Los instantes `t` son los de la escena,
 * en segundos: pueden ser negativos, y entonces hay silencio hasta `t = 0`.
 */

import type { Pulso } from "../puente/contratos";
import { Instrumento, type NotaSonora } from "./instrumento";
import { crearMetronomo } from "./metronomo";
import { HORIZONTE, INTERVALO, type Programador } from "./programador";
import { Recorrido, type Tramo } from "./recorrido";

/** Margen, en segundos, para que el audio esté programado antes de sonar. */
export const MARGEN = 0.05;

/** Subida y bajada de volumen que evita un chasquido al cortar, en segundos. */
export const FUNDIDO = 0.01;

export type Version = "original" | "transportada";

/** Un audio que va más despacio y dura más. `velocidad` es la parte de la normal. */
export interface Lento {
  velocidad: number;
  audio: AudioBuffer;
}

/** Cada vuelta de un trozo que se repite es una fuente distinta. */
interface Sonando {
  fuente: AudioBufferSourceNode;
  volumen: GainNode;
  empieza: number;
  acaba: number;
}

export class Reproductor {
  readonly #contexto: AudioContext;
  readonly #metronomo: Programador<Pulso>;
  /** Los clics de antes de empezar. Van aparte de los del metrónomo, que se puede quitar. */
  readonly #cuenta: Programador<Pulso>;
  readonly #instrumento: Instrumento;
  /** El volumen de la canción, sea cual sea la versión, y el de las notas. */
  readonly #volumenes: Record<"cancion" | "notas", GainNode>;
  readonly #audios: Record<Version, AudioBuffer | null>;
  #version: Version = "original";
  #lento: Lento | null = null;
  #tramo: Tramo | null = null;
  /** Nulo si no suena nada. */
  #recorrido: Recorrido | null = null;
  #sonando: Sonando[] = [];
  /** La primera vuelta que falta por programar. */
  #vuelta = 0;
  #intervalo: ReturnType<typeof setInterval> | undefined;

  constructor(contexto: AudioContext, original: AudioBuffer) {
    this.#contexto = contexto;
    this.#volumenes = { cancion: contexto.createGain(), notas: contexto.createGain() };
    this.#volumenes.cancion.connect(contexto.destination);
    this.#volumenes.notas.connect(contexto.destination);
    this.#metronomo = crearMetronomo(contexto);
    this.#cuenta = crearMetronomo(contexto);
    this.#instrumento = new Instrumento(contexto, this.#volumenes.notas);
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
    this.#instrumento.notas.poner(notas);
  }

  /** Hace sonar una nota ahora mismo, aunque la canción esté parada. */
  tocar(midi: number, sola = true): void {
    this.#despertar();
    this.#instrumento.tocar(midi, sola);
  }

  /** Para que esas notas suenen sin retraso la primera vez. */
  preparar(alturas: Iterable<number>): void {
    this.#instrumento.preparar(alturas);
  }

  /** De 0 a 1. Sin volumen, la canción sigue avanzando. */
  ponerVolumen(de: "cancion" | "notas", volumen: number): void {
    const { gain } = this.#volumenes[de];
    const ahora = this.#contexto.currentTime;
    gain.cancelScheduledValues(ahora);
    gain.setValueAtTime(gain.value, ahora);
    gain.linearRampToValueAtTime(volumen, ahora + FUNDIDO);
  }

  /** Pasa a oír una versión lenta sin cambiar de instante. Con `null`, vuelve a la normal. */
  ponerLento(lento: Lento | null): void {
    if (lento === this.#lento) return;
    const t = this.#recorrido && this.posicion(0);
    this.#lento = lento;
    if (t !== null) this.reproducir(t);
  }

  /** Repite ese trozo de la canción. Con `null`, deja de repetir. */
  ponerTramo(tramo: Tramo | null): void {
    const t = this.#recorrido && this.posicion(0);
    this.#tramo = tramo;
    if (t !== null) this.reproducir(t);
  }

  /** Cambia de una versión a otra sin moverse del instante que está sonando. */
  escuchar(version: Version): void {
    if (version !== this.#version && this.#audios[version]) this.#cambiar(version);
  }

  /**
   * Empieza en el instante `desde` y corta lo que estuviera sonando. Si se repite un trozo
   * y ese instante no está en él, empieza por el principio del trozo.
   *
   * Los pulsos de `cuenta`, anteriores a `desde`, se oyen antes, con la canción callada.
   */
  reproducir(desde: number, cuenta: readonly Pulso[] = []): void {
    this.callar();
    this.#despertar();
    const tramo = this.#tramo;
    const fuera = tramo && (desde < tramo.inicio || desde >= tramo.fin);
    const velocidad = this.#lento?.velocidad ?? 1;
    const previa = cuenta[0] ? this.#contar(cuenta, velocidad) : null;
    const comienzo = previa ? previa.momento(desde) : this.#contexto.currentTime + MARGEN;
    this.#recorrido = new Recorrido(comienzo, fuera ? tramo.inicio : desde, velocidad, tramo);
    this.#vuelta = 1;
    this.#empezar(comienzo, this.#recorrido.desde);
    this.#programarVueltas();
    if (tramo) this.#intervalo = setInterval(() => this.#programarVueltas(), INTERVALO);
    this.#metronomo.empezar(this.#recorrido);
    this.#instrumento.notas.empezar(this.#recorrido);
  }

  callar(): void {
    clearInterval(this.#intervalo);
    this.#metronomo.callar();
    this.#cuenta.callar();
    this.#instrumento.notas.callar();
    this.#terminar(this.#contexto.currentTime);
    this.#recorrido = null;
  }

  /**
   * Instante de la escena que se oye ahora. `latencia` son los segundos que el
   * sonido tarda de más en llegar, aparte de lo que ya declara el sistema.
   *
   * Hasta que sale el primer sonido se queda en el instante de partida.
   */
  posicion(latencia: number): number {
    if (!this.#recorrido) throw new Error("No hay nada sonando.");
    const momento = momentoQueSuena(this.#contexto) - latencia;
    return this.#recorrido.instante(Math.max(this.#recorrido.comienzo, momento));
  }

  /**
   * Instante que se oía al pulsar una tecla. `marca` es la hora del evento, en milisegundos,
   * y `retraso`, los segundos que se tarda en pulsarla. En la cuenta atrás es anterior al
   * de partida.
   */
  instanteAl(marca: number, retraso: number): number {
    if (!this.#recorrido) throw new Error("No hay nada sonando.");
    return this.#recorrido.instante(momentoQueSuena(this.#contexto, marca) - retraso);
  }

  /** Desde dónde se ha empezado a oír, y a qué parte de la velocidad normal. */
  get marcha(): { desde: number; velocidad: number } | null {
    return this.#recorrido;
  }

  /** Segundos de reloj que faltan para que empiece. */
  get falta(): number {
    if (!this.#recorrido) return 0;
    return Math.max(0, this.#recorrido.comienzo - momentoQueSuena(this.#contexto));
  }

  /** Solo los clics, sin la canción. Da qué instante de ellos se oía en cada hora. */
  contar(pulsos: readonly Pulso[]): (marca: number) => number {
    this.callar();
    this.#despertar();
    const recorrido = this.#contar(pulsos, 1);
    return (marca) => recorrido.instante(momentoQueSuena(this.#contexto, marca));
  }

  async cerrar(): Promise<void> {
    this.callar();
    await this.#contexto.close();
  }

  #contar(pulsos: readonly Pulso[], velocidad: number): Recorrido {
    const comienzo = this.#contexto.currentTime + MARGEN;
    const recorrido = new Recorrido(comienzo, pulsos[0]!.t, velocidad);
    this.#cuenta.poner(pulsos);
    this.#cuenta.empezar(recorrido);
    return recorrido;
  }

  #despertar(): void {
    // Con el contexto en espera el reloj no avanza: se puede programar ya.
    if (this.#contexto.state !== "running") this.#contexto.resume().catch(console.error);
  }

  #cambiar(version: Version): void {
    this.#version = version;
    // La lenta es de la versión anterior.
    if (this.#lento) return this.ponerLento(null);
    if (!this.#recorrido) return;
    // Si se acaba de pulsar «Reproducir», la anterior aún no ha empezado.
    const cruce = Math.max(this.#contexto.currentTime + MARGEN, this.#recorrido.comienzo);
    this.#terminar(cruce);
    this.#empezar(cruce, this.#recorrido.instante(cruce));
    this.#vuelta = this.#recorrido.vuelta(cruce) + 1;
    this.#programarVueltas();
  }

  /** Cada vuelta entra un poco antes, para que su primer golpe suene entero. */
  #programarVueltas(): void {
    const recorrido = this.#recorrido!;
    const { tramo, velocidad } = recorrido;
    if (!tramo) return;
    while (true) {
      const cuando = recorrido.momento(tramo.inicio, this.#vuelta) - FUNDIDO;
      if (cuando > this.#contexto.currentTime + HORIZONTE) return;
      this.#terminar(cuando);
      this.#empezar(cuando, tramo.inicio - FUNDIDO * velocidad);
      this.#vuelta++;
    }
  }

  #empezar(cuando: number, t: number): void {
    const contexto = this.#contexto;
    const { velocidad } = this.#recorrido!;
    const fuente = contexto.createBufferSource();
    const volumen = contexto.createGain();
    fuente.buffer = this.#lento?.audio ?? this.#audios[this.#version];
    fuente.connect(volumen).connect(this.#volumenes.cancion);
    if (t > 0) {
      volumen.gain.setValueAtTime(0, cuando);
      volumen.gain.linearRampToValueAtTime(1, cuando + FUNDIDO);
    }
    fuente.start(cuando + Math.max(0, -t) / velocidad, Math.max(0, t) / velocidad);
    this.#sonando.push({ fuente, volumen, empieza: cuando, acaba: Infinity });
  }

  /** Corta en ese momento lo que siga sonando entonces. */
  #terminar(cuando: number): void {
    const ahora = this.#contexto.currentTime;
    this.#sonando = this.#sonando.filter(({ acaba }) => acaba > ahora);
    for (const sonido of this.#sonando) {
      const { fuente, volumen, empieza, acaba } = sonido;
      if (acaba <= cuando) continue;
      sonido.acaba = cuando + FUNDIDO;
      if (empieza > cuando) {
        // Era de una vuelta que ya no va a sonar.
        fuente.stop();
        continue;
      }
      // Si se corta ahora mismo, puede estar todavía subiendo.
      const actual = cuando > ahora ? 1 : volumen.gain.value;
      volumen.gain.cancelScheduledValues(cuando);
      volumen.gain.setValueAtTime(actual, cuando);
      volumen.gain.linearRampToValueAtTime(0, cuando + FUNDIDO);
      fuente.stop(cuando + FUNDIDO);
    }
  }
}

/**
 * Momento del reloj del AudioContext que sale por los altavoces ahora, o a la hora `marca`,
 * que va en milisegundos, como `performance.now()` y como la de los eventos.
 *
 * `currentTime` va por delante y avanza a saltos, uno por cada bloque de audio.
 * `getOutputTimestamp` da la salida real y cuándo se midió.
 */
export function momentoQueSuena(contexto: AudioContext, marca?: number): number {
  const { contextTime = 0, performanceTime = 0 } = contexto.getOutputTimestamp();
  // Recién arrancado todavía no hay medida.
  if (performanceTime <= 0) {
    const pasado = marca === undefined ? 0 : (performance.now() - marca) / 1000;
    return contexto.currentTime - (contexto.outputLatency || 0) - pasado;
  }
  const medido = contextTime + ((marca ?? performance.now()) - performanceTime) / 1000;
  return Math.min(medido, contexto.currentTime);
}
