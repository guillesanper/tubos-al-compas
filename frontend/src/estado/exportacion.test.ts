import { beforeEach, expect, test, vi } from "vitest";
import type { Exportacion, VideoExportado } from "../exportador/exportar";
import type { Escena, Proyecto, Trabajo } from "../puente/contratos";
import { bien, publicar, trabajo } from "../puente/puente.prueba";
import { ErrorPuente } from "../puente/puente";
import { usarExportacion } from "./exportacion";
import { usarProyecto } from "./proyecto";
import { usarReproduccion } from "./reproduccion";
import { usarTransporte } from "./transporte";

const simulado = vi.hoisted(() => ({ exportarVideo: vi.fn() }));
vi.mock("../exportador/exportar", () => ({ exportarVideo: simulado.exportarVideo }));

const escena = { titulo: "Prueba", duracion: 8 } as Escena;
const cancion = { nombre: "Archivo", audio: "http://x/medios/1", duracion: 8, sha256: "ab" };
const proyecto = { cancion, escena } as Proyecto;
const video: VideoExportado = { id: "recepciones/1", fotogramas: 300, tamano: 9 };
const guardado = { ruta: "C:\\Vídeos\\Prueba.mp4", tamano: 10 };
const error = { codigo: "x", mensaje: "Qué ha pasado.", solucion: "Cómo se arregla." };

const estado = () => usarExportacion.getState();
const elegir = vi.fn(() => bien({ destino: { id: "d", ruta: guardado.ruta } as never }));
const unir = vi.fn((..._: unknown[]) => bien({ job_id: "1" }));
const cancelar = vi.fn((_: string) => bien(trabajo({})));
let consultas: Array<Partial<Trabajo>>;

/** Una exportación que no acaba hasta que se cancela, como la de verdad. */
const hastaCancelar = ({ senal }: Exportacion) =>
  new Promise((_, rechazar) =>
    senal!.addEventListener("abort", () => rechazar(senal!.reason)),
  );

beforeEach(() => {
  vi.clearAllMocks();
  usarExportacion.setState(usarExportacion.getInitialState(), true);
  usarReproduccion.setState(usarReproduccion.getInitialState(), true);
  usarTransporte.setState(usarTransporte.getInitialState(), true);
  usarProyecto.setState({ proyecto, escena, imagen: null });
  usarReproduccion.getState().ajustar({ anticipacion: 1.5, fondo: "blanco", latencia: 0.2 });
  simulado.exportarVideo.mockReset().mockResolvedValue(video);
  consultas = [{ progreso: 0.5 }, { estado: "completado", progreso: 1, resultado: guardado }];
  publicar({
    elegir_destino: elegir,
    unir_video: unir,
    cancelar_trabajo: cancelar,
    consultar_trabajo: () => bien(trabajo(consultas.length > 1 ? consultas.shift()! : consultas[0]!)),
  });
});

test("crea el vídeo, le une el audio y enseña dónde está", async () => {
  estado().elegirFormato({ alto: 720 });
  estado().elegirFormato({ fps: 30 });
  await estado().exportar();
  expect(elegir).toHaveBeenCalledWith("Prueba");
  expect(simulado.exportarVideo.mock.lastCall![0]).toMatchObject({
    escena,
    ajustes: { anticipacion: 1.5, fondo: "blanco", imagen: null },
    formato: { ancho: 1280, alto: 720, fps: 30 },
  });
  expect(unir).toHaveBeenCalledExactlyOnceWith("recepciones/1", 9, cancion.audio, 1.5, 10, "d");
  expect(estado()).toMatchObject({ fase: "parada", guardado, error: null, cancelada: false });
});

test("el audio se retrasa lo mismo que el vídeo aunque cambien los ajustes", async () => {
  simulado.exportarVideo.mockImplementation(async () => {
    usarReproduccion.getState().ajustar({ anticipacion: 4, fondo: "oscuro" });
    estado().elegirFormato({ fps: 30 });
    return video;
  });
  await estado().exportar();
  expect(simulado.exportarVideo.mock.lastCall![0]).toMatchObject({
    ajustes: { anticipacion: 1.5, fondo: "blanco" },
  });
  // 300 fotogramas a 60 por segundo.
  expect(unir.mock.lastCall!.slice(3, 5)).toEqual([1.5, 5]);
});

test("el vídeo lleva la versión que se oye, aunque se cambie mientras se crea", async () => {
  const resultado = { audio: "http://x/medios/2", duracion: 8, semitonos: 2, variante: "r3" as const };
  usarTransporte.setState({ resultado, version: "transportada" });
  simulado.exportarVideo.mockImplementationOnce(async () => {
    usarTransporte.setState({ version: "original" });
    return video;
  });
  await estado().exportar();
  expect(unir.mock.lastCall![2]).toBe(resultado.audio);
  consultas = [{ estado: "completado", resultado: guardado }];
  await estado().exportar();
  expect(unir.mock.lastCall![2]).toBe(cancion.audio);
});

test("el vídeo lleva la imagen que había al empezar, aunque se cambie o se quite", async () => {
  const imagen = { id: "a", nombre: "a.png", animada: false, mapa: {} as ImageBitmap, velo: 0.4 };
  usarProyecto.setState({ imagen });
  simulado.exportarVideo.mockImplementationOnce(async ({ ajustes }: Exportacion) => {
    usarProyecto.getState().ponerImagen({ ...imagen, velo: 0.9 });
    usarProyecto.getState().ponerImagen(null);
    expect(ajustes.imagen).toEqual(imagen);
    return video;
  });
  await estado().exportar();
  expect(estado()).toMatchObject({ guardado, error: null });
  expect(imagen.velo).toBe(0.4);
});

test("cerrar el diálogo sin elegir no exporta ni es un error", async () => {
  elegir.mockReturnValueOnce(bien({ destino: null as never }));
  await estado().exportar();
  expect(simulado.exportarVideo).not.toHaveBeenCalled();
  expect(estado()).toMatchObject({ fase: "parada", error: null, cancelada: false });
});

test("cancelar mientras se crea el vídeo no inicia la unión", async () => {
  simulado.exportarVideo.mockImplementation(hastaCancelar);
  const exportacion = estado().exportar();
  await vi.waitFor(() => expect(estado().fase).toBe("video"));
  estado().cancelar();
  await exportacion;
  expect(unir).not.toHaveBeenCalled();
  expect(estado()).toMatchObject({ fase: "parada", cancelada: true, cancelando: false, error: null });
});

test("cancelar durante la unión cancela el trabajo", async () => {
  consultas = [{ progreso: 0.5 }];
  const exportacion = estado().exportar();
  // Desde que existe el trabajo, aunque todavía no se conozca su avance.
  await vi.waitFor(() => expect(unir).toHaveBeenCalled());
  estado().cancelar();
  await vi.waitFor(() => expect(cancelar).toHaveBeenCalledExactlyOnceWith("1"));
  consultas = [{ estado: "cancelado" }];
  await exportacion;
  expect(estado()).toMatchObject({ cancelada: true, guardado: null, error: null });
});

test("cancelar entre las dos partes entrega el vídeo al trabajo, que lo borra", async () => {
  simulado.exportarVideo.mockImplementation(async () => {
    estado().cancelar();
    return video;
  });
  consultas = [{ estado: "cancelado" }];
  await estado().exportar();
  expect(unir).toHaveBeenCalledOnce();
  expect(cancelar).toHaveBeenCalledExactlyOnceWith("1");
  expect(estado()).toMatchObject({ cancelada: true, error: null });
});

test.each([
  ["al elegir", () => elegir.mockReturnValueOnce({ ok: false, datos: null, error } as never)],
  ["al crear el vídeo", () => simulado.exportarVideo.mockRejectedValue(new ErrorPuente(error))],
  ["al unir", () => (consultas = [{ estado: "error", error }])],
])("un fallo %s se explica y permite reintentar", async (_, preparar) => {
  preparar();
  await estado().exportar();
  expect(estado()).toMatchObject({ fase: "parada", error, cancelada: false, guardado: null });
  simulado.exportarVideo.mockResolvedValue(video);
  consultas = [{ estado: "completado", resultado: guardado }];
  await estado().exportar();
  expect(estado()).toMatchObject({ error: null, guardado });
});

test("si cambia de vía, el avance vuelve a empezar", async () => {
  const avances: unknown[] = [];
  simulado.exportarVideo.mockImplementation(async ({ alAvanzar, alElegirVia }) => {
    alElegirVia("webcodecs");
    alAvanzar(120, 300);
    alElegirVia("ffmpeg");
    avances.push([estado().via, estado().fotogramas.hechos]);
    return video;
  });
  await estado().exportar();
  expect(avances).toEqual([["ffmpeg", 0]]);
  expect(estado()).toMatchObject({ error: null, guardado });
});
