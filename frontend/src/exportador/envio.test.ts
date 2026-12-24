import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { crearEnvio } from "./envio";

const pedir = vi.fn(async (..._: Parameters<typeof fetch>) => new Response(null, { status: 204 }));
const direccion = "http://127.0.0.1:1/clave/recepciones/1";

beforeEach(() => {
  pedir.mockClear();
  vi.stubGlobal("fetch", pedir);
  vi.spyOn(console, "error").mockImplementation(() => {});
});
afterEach(() => vi.restoreAllMocks());

const escribir = (alEnviar = (_: number) => {}) =>
  crearEnvio(direccion, alEnviar)
    .getWriter()
    .write({ data: new Uint8Array(10), position: 100 });

test("cada trozo lleva su posición", async () => {
  const alEnviar = vi.fn();
  await escribir(alEnviar);
  expect(pedir).toHaveBeenCalledWith(
    direccion,
    expect.objectContaining({ method: "PUT", headers: { "Content-Range": "bytes 100-109/*" } }),
  );
  expect(alEnviar).toHaveBeenCalledWith(110);
});

test("distingue un disco lleno de otros fallos", async () => {
  pedir.mockResolvedValueOnce(new Response(null, { status: 507 }));
  await expect(escribir()).rejects.toMatchObject({ detalle: { codigo: "video_sin_espacio" } });
  pedir.mockRejectedValueOnce(new TypeError("Failed to fetch"));
  await expect(escribir()).rejects.toMatchObject({ detalle: { codigo: "video_no_enviado" } });
});
