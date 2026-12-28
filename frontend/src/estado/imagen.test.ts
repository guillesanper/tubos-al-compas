import { beforeEach, expect, test, vi } from "vitest";
import { ContextoSimulado } from "../audio/contexto.prueba";
import { VELO_INICIAL } from "../motor-animacion/imagen";
import type { ImagenFondo, Proyecto, Trabajo } from "../puente/contratos";
import { bien, NUEVO, publicar, trabajo } from "../puente/puente.prueba";
import { usarImagen } from "./imagen";
import { usarProyecto } from "./proyecto";

const escena = { titulo: "Mía", duracion: 60, tubos: [], golpes: [], pulsos: [], compases: [] };
const proyecto: Proyecto = {
  cancion: { nombre: "Mía", audio: "http://x/medios/1", duracion: 60, sha256: "ab" },
  onda: { direccion: "http://x/medios/onda", tramos_por_segundo: 200 },
  partitura: { ritmo: null, notas: [] },
  deteccion: null,
  escena,
};
const error = { codigo: "imagen_danada", mensaje: "Está dañada.", solucion: "Elige otra." };
const foto = (id: string): ImagenFondo => ({
  id, nombre: `${id}.jpg`, direccion: `http://x/medios/${id}`, animada: false,
});
const mapa = { width: 4, height: 3 };
const estado = () => usarImagen.getState();
const puesta = () => usarProyecto.getState().imagen;

/** Cómo acaba la siguiente imagen que se elija. */
let final: Partial<Trabajo>;
const elegirImagen = vi.fn();
const cancelar = vi.fn((_: string) => bien(trabajo({})));

beforeEach(async () => {
  usarProyecto.setState(usarProyecto.getInitialState(), true);
  usarImagen.setState(usarImagen.getInitialState(), true);
  vi.stubGlobal("AudioContext", ContextoSimulado);
  vi.stubGlobal("fetch", async () => new Response(new ArrayBuffer(8)));
  vi.stubGlobal("createImageBitmap", async () => mapa);
  cancelar.mockClear();
  elegirImagen.mockReset().mockImplementation(() => bien({ job_id: "imagen" }));
  final = { estado: "completado", resultado: foto("a") };
  publicar({
    importar_cancion: () => bien({ job_id: "cancion" }),
    componer_escena: () => bien(escena),
    elegir_imagen: elegirImagen,
    cancelar_trabajo: cancelar,
    consultar_trabajo: (id) =>
      bien(trabajo(id === "imagen" ? final : { estado: "completado", resultado: proyecto })),
  });
  await usarProyecto.getState().crear(...NUEVO);
});

test("se pone con un velo que deja leer, y al cambiarla se conserva el elegido", async () => {
  await estado().elegir();
  expect(puesta()).toEqual({ id: "a", nombre: "a.jpg", animada: false, mapa, velo: VELO_INICIAL });
  estado().ajustarVelo(0.3);
  final = { estado: "completado", resultado: foto("b") };
  await estado().elegir();
  expect(puesta()).toMatchObject({ id: "b", velo: 0.3 });
  estado().quitar();
  expect(puesta()).toBeNull();
  estado().ajustarVelo(0.5);
  expect(puesta()).toBeNull();
  expect(estado()).toMatchObject({ eligiendo: false, error: null });
});

test("si se cierra el diálogo, falla o se cancela, se queda la que había", async () => {
  vi.spyOn(console, "error").mockImplementation(() => {});
  await estado().elegir();
  const antes = puesta();
  elegirImagen.mockImplementationOnce(() => bien({ job_id: null }));
  await estado().elegir();
  expect(estado()).toMatchObject({ eligiendo: false, error: null });
  final = { estado: "error", error };
  await estado().elegir();
  expect(estado()).toMatchObject({ eligiendo: false, error });
  final = { estado: "cancelado" };
  await estado().elegir();
  expect(estado()).toMatchObject({ eligiendo: false, error: null });
  final = { estado: "completado", resultado: foto("b") };
  vi.stubGlobal("fetch", async () => new Response(null, { status: 404 }));
  await estado().elegir();
  expect(estado().error).toMatchObject({ codigo: "imagen_no_disponible" });
  expect(puesta()).toBe(antes);
  vi.restoreAllMocks();
});

test("se puede cancelar mientras se prepara, y no se elige dos veces a la vez", async () => {
  final = { estado: "en_curso", progreso: 0.5 };
  const eligiendo = estado().elegir();
  await vi.waitFor(() => expect(estado().trabajo?.progreso).toBe(0.5));
  await estado().elegir();
  expect(elegirImagen).toHaveBeenCalledOnce();
  await estado().cancelar();
  expect(cancelar).toHaveBeenCalledOnce();
  final = { estado: "cancelado" };
  await eligiendo;
  expect(puesta()).toBeNull();
});

test("al abrir otra canción no se queda la imagen, ni llega la que se preparaba", async () => {
  await estado().elegir();
  usarImagen.setState({ error });
  await usarProyecto.getState().crear(...NUEVO);
  expect(puesta()).toBeNull();
  expect(estado().error).toBeNull();

  final = { estado: "en_curso" };
  const eligiendo = estado().elegir();
  await vi.waitFor(() => expect(estado().trabajo).not.toBeNull());
  await usarProyecto.getState().crear(...NUEVO);
  final = { estado: "completado", resultado: foto("b") };
  await eligiendo;
  expect(puesta()).toBeNull();
  expect(estado().eligiendo).toBe(false);
});
