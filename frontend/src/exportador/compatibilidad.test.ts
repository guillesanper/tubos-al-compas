import { afterEach, expect, test, vi } from "vitest";
import { admiteH264, buscarConfiguracion } from "./compatibilidad";

const alto = { ancho: 1920, alto: 1080, fps: 60 } as const;
const admitir = (admitido: (codec: string) => boolean) =>
  vi.stubGlobal("VideoEncoder", {
    isConfigSupported: async (configuracion: VideoEncoderConfig) => ({
      supported: admitido(configuracion.codec),
      config: configuracion,
    }),
  });

afterEach(() => vi.unstubAllGlobals());

test("sin WebCodecs no hay H.264", async () => {
  expect(await admiteH264(alto)).toBe(false);
});

test("si el equipo rechaza todos los perfiles, no hay H.264", async () => {
  admitir(() => false);
  expect(await admiteH264(alto)).toBe(false);
});

test("usa el mejor perfil admitido y el nivel del formato", async () => {
  admitir(() => true);
  expect((await buscarConfiguracion(alto))?.codec).toBe("avc1.64002a");
  admitir((codec) => codec.startsWith("avc1.4200"));
  expect((await buscarConfiguracion({ ancho: 1280, alto: 720, fps: 30 }))?.codec).toBe(
    "avc1.42001f",
  );
});

test("pide que no se descarten fotogramas", async () => {
  admitir(() => true);
  expect((await buscarConfiguracion(alto))?.latencyMode).toBe("quality");
});
