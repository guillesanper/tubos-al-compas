import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { Codificador, COLA_MAXIMA } from "./codificador";

/** Codificador que solo avanza cuando lo pide la prueba. */
class CodificadorSimulado {
  static ultimo: CodificadorSimulado;
  encodeQueueSize = 0;
  ondequeue: (() => void) | null = null;
  claves: boolean[] = [];
  configure = vi.fn();
  close = vi.fn();
  flush = vi.fn(async () => {
    while (this.encodeQueueSize > 0) this.sacar();
  });
  readonly salidas: VideoEncoderInit;

  constructor(salidas: VideoEncoderInit) {
    this.salidas = salidas;
    CodificadorSimulado.ultimo = this;
  }

  encode(_: VideoFrame, opciones: VideoEncoderEncodeOptions) {
    this.encodeQueueSize++;
    this.claves.push(opciones.keyFrame!);
  }

  sacar() {
    this.encodeQueueSize--;
    this.salidas.output({} as EncodedVideoChunk);
    this.ondequeue?.();
  }
}

const cerrar = vi.fn();
const marcas: number[] = [];
const lienzo = {} as OffscreenCanvas;
const crear = (alSalir = async () => {}) => {
  const codificador = new Codificador({} as VideoEncoderConfig, 60, alSalir);
  return { codificador, simulado: CodificadorSimulado.ultimo };
};
const haTerminado = async (promesa: Promise<void>) => {
  const espera = new Promise((seguir) => setTimeout(() => seguir("espera"), 5));
  return (await Promise.race([promesa.then(() => "fin"), espera])) === "fin";
};

beforeEach(() => {
  cerrar.mockClear();
  marcas.length = 0;
  vi.stubGlobal("VideoEncoder", CodificadorSimulado);
  vi.stubGlobal(
    "VideoFrame",
    class {
      close = cerrar;
      constructor(_: unknown, { timestamp }: VideoFrameInit) {
        marcas.push(timestamp!);
      }
    },
  );
});
afterEach(() => vi.unstubAllGlobals());

test("con la cola llena espera a que salga un fotograma", async () => {
  const { codificador, simulado } = crear();
  for (let n = 0; n < COLA_MAXIMA - 1; n++) await codificador.codificar(lienzo, n);
  const lleno = codificador.codificar(lienzo, COLA_MAXIMA - 1);
  expect(await haTerminado(lleno)).toBe(false);
  simulado.sacar();
  expect(await haTerminado(lleno)).toBe(true);
  expect(cerrar).toHaveBeenCalledTimes(COLA_MAXIMA);
});

test("si falla con la cola llena, no se queda esperando", async () => {
  const { codificador, simulado } = crear();
  for (let n = 0; n < COLA_MAXIMA - 1; n++) await codificador.codificar(lienzo, n);
  const lleno = codificador.codificar(lienzo, COLA_MAXIMA - 1);
  const fallo = new DOMException("sin memoria", "EncodingError");
  simulado.salidas.error(fallo);
  await expect(lleno).rejects.toBe(fallo);
  await expect(codificador.terminar()).rejects.toBe(fallo);
});

test("espera al envío, y si falla lo dice", async () => {
  const envio: { rechazar: (fallo: Error) => void } = { rechazar: () => {} };
  const { codificador, simulado } = crear(
    () => new Promise((_, rechazar) => (envio.rechazar = rechazar)),
  );
  await codificador.codificar(lienzo, 0);
  simulado.sacar();
  const siguiente = codificador.codificar(lienzo, 1);
  expect(await haTerminado(siguiente)).toBe(false);
  envio.rechazar(new Error("sin servidor"));
  await expect(siguiente).rejects.toThrow("sin servidor");
});

test("las marcas salen del número y hay una clave cada 2 segundos", async () => {
  const { codificador, simulado } = crear();
  for (let n = 0; n <= 240; n++) {
    await codificador.codificar(lienzo, n);
    simulado.sacar();
  }
  expect(marcas.slice(0, 4)).toEqual([0, 16667, 33333, 50000]);
  expect(marcas[240]).toBe(4_000_000);
  expect(simulado.claves.flatMap((clave, n) => (clave ? [n] : []))).toEqual([0, 120, 240]);
  await codificador.terminar();
  expect(simulado.close).toHaveBeenCalled();
});
