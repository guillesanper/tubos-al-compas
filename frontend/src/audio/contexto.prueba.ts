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
      start(cuando: number, desplazamiento: number) {
        arranque = { cuando, desplazamiento, parada: null };
        arranques.push(arranque);
      },
      stop(cuando: number) {
        arranque.parada = cuando;
      },
    };
  }
}
