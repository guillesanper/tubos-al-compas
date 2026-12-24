/** Fotogramas en espera. Cada uno ocupa unos 8 MB a 1080p. */
export const COLA_MAXIMA = 4;
const SEGUNDOS_ENTRE_CLAVES = 2;

type AlSalir = (trozo: EncodedVideoChunk, datos?: EncodedVideoChunkMetadata) => Promise<void>;

/**
 * `VideoEncoder` con la cola limitada. Si algo falla, lo dice en la siguiente
 * llamada: el navegador deja de avisar y esperar sin más no terminaría nunca.
 */
export class Codificador {
  private readonly codificador: VideoEncoder;
  private readonly fps: number;
  private fallo: unknown = null;
  private despertar = () => {};
  /** El último envío, que termina después que los anteriores. */
  private salida: Promise<void> = Promise.resolve();

  constructor(configuracion: VideoEncoderConfig, fps: number, alSalir: AlSalir) {
    this.fps = fps;
    this.codificador = new VideoEncoder({
      output: (trozo, datos) => {
        const envio = alSalir(trozo, datos);
        this.salida = Promise.all([this.salida, envio]).then(
          () => {},
          (fallo) => this.fallar(fallo),
        );
      },
      error: (fallo) => this.fallar(fallo),
    });
    this.codificador.ondequeue = () => this.despertar();
    this.codificador.configure(configuracion);
  }

  /** Codifica el lienzo como fotograma `n` y vuelve cuando se puede dar el siguiente. */
  async codificar(lienzo: OffscreenCanvas, n: number): Promise<void> {
    this.comprobar();
    const microsegundos = (numero: number) => Math.round((numero * 1e6) / this.fps);
    const fotograma = new VideoFrame(lienzo, {
      timestamp: microsegundos(n),
      duration: microsegundos(n + 1) - microsegundos(n),
    });
    try {
      const keyFrame = n % (this.fps * SEGUNDOS_ENTRE_CLAVES) === 0;
      this.codificador.encode(fotograma, { keyFrame });
    } finally {
      fotograma.close();
    }
    while (!this.fallo && this.codificador.encodeQueueSize >= COLA_MAXIMA) {
      await new Promise<void>((seguir) => {
        this.despertar = seguir;
      });
    }
    await this.salida;
    this.comprobar();
  }

  /** Espera a que salga todo lo que queda en la cola. */
  async terminar(): Promise<void> {
    this.comprobar();
    try {
      await this.codificador.flush();
    } catch (fallo) {
      this.fallar(fallo);
    }
    await this.salida;
    this.comprobar();
    this.codificador.close();
  }

  private fallar(fallo: unknown): void {
    this.fallo ??= fallo;
    this.despertar();
  }

  private comprobar(): void {
    if (this.fallo) throw this.fallo;
  }
}
