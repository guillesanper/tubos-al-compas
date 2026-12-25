/** Solo para las pruebas: un AudioContext cuyo reloj se mueve a mano. */

export interface Arranque {
  cuando: number;
  desplazamiento: number;
  parada: number | null;
}

export class ContextoSimulado {
  static ultimo: ContextoSimulado;

  state = "suspended";
  currentTime = 0;
  sampleRate = 48000;
  /** Lo que el sistema dice que tarda en salir el sonido. */
  outputLatency = 0;
  destination = {};
  arranques: Arranque[] = [];

  constructor() {
    ContextoSimulado.ultimo = this;
  }

  /** Sin medida de la salida: se usan `currentTime` y `outputLatency`. */
  getOutputTimestamp(): AudioTimestamp {
    return { contextTime: 0, performanceTime: 0 };
  }

  async resume() {
    this.state = "running";
  }

  async close() {
    this.state = "closed";
  }

  async decodeAudioData() {
    return {};
  }

  createBuffer(_canales: number, longitud: number) {
    const muestras = new Float32Array(longitud);
    return { getChannelData: () => muestras };
  }

  createGain() {
    const gain = {
      value: 1,
      setValueAtTime() {},
      linearRampToValueAtTime() {},
      cancelScheduledValues() {},
    };
    return { gain, connect: (destino: unknown) => destino };
  }

  createBufferSource() {
    const { arranques } = this;
    let arranque: Arranque;
    return {
      buffer: null,
      connect: (destino: unknown) => destino,
      start(cuando: number, desplazamiento = 0) {
        arranque = { cuando, desplazamiento, parada: null };
        arranques.push(arranque);
      },
      stop: (cuando = this.currentTime) => {
        arranque.parada = cuando;
      },
    };
  }
}
