import { beforeEach, expect, test, vi } from "vitest";
import { ContextoSimulado } from "../audio/contexto.prueba";
import type { Escena, Proyecto } from "../puente/contratos";
import { bien, NUEVO, publicar, trabajo } from "../puente/puente.prueba";
import { usarProyecto } from "./proyecto";

const tubo = { midi: 60, nombre: "Do", color: "#e53935", longitud: 1 };
const crear = (nombre: string): Proyecto => ({
  onda: { direccion: "http://x/medios/onda", tramos_por_segundo: 200 },
  partitura: { ritmo: null, notas: [] },
  deteccion: null,
  cancion: { nombre, audio: `http://x/medios/${nombre}`, duracion: 60, sha256: "ab" },
  escena: { titulo: nombre, duracion: 60, tubos: [tubo], golpes: [], pulsos: [], compases: [] },
});
const estado = () => usarProyecto.getState();
const escena = (): Escena => estado().escena!;
const importar_cancion = () => bien({ job_id: "1" });

/** El backend termina con ese proyecto. */
const elegir = (proyecto: Proyecto) => {
  publicar({
    importar_cancion,
    consultar_trabajo: () => bien(trabajo({ estado: "completado", resultado: proyecto })),
  });
  return estado().crear(...NUEVO);
};

beforeEach(() => {
  usarProyecto.setState(usarProyecto.getInitialState(), true);
  vi.stubGlobal("AudioContext", ContextoSimulado);
  vi.stubGlobal("fetch", async () => new Response(new ArrayBuffer(8)));
});

test("abre una canción propia o la demostración, y solo una cada vez", async () => {
  const primera = crear("Primera");
  await Promise.all([elegir(primera), estado().abrirDemostracion()]);
  expect(estado()).toMatchObject({ proyecto: primera, titulo: "Primera", abriendo: false });
  const contexto = ContextoSimulado.ultimo;

  const demostracion = crear("Himno");
  publicar({
    preparar_demostracion: () => bien({ job_id: "2" }),
    consultar_trabajo: () => bien(trabajo({ estado: "completado", resultado: demostracion })),
  });
  await estado().abrirDemostracion();
  expect(estado().proyecto).toBe(demostracion);
  expect(contexto.state).toBe("closed");
});

test("el título cambia en el vídeo, no en la canción, y no pasa a la siguiente", async () => {
  await elegir(crear("Primera"));
  estado().cambiarTitulo("Mi canción ");
  // El espacio se conserva mientras se escribe.
  expect(estado().titulo).toBe("Mi canción ");
  expect(escena().titulo).toBe("Mi canción");
  expect(estado().proyecto!.cancion.nombre).toBe("Primera");
  await elegir(crear("Segunda"));
  expect(escena().titulo).toBe("Segunda");
  // El que se escribe al crear el proyecto manda sobre el de la canción.
  await estado().crear("c", " Para 3.º ", { numerador: 3, denominador: 4 });
  expect(estado().titulo).toBe("Para 3.º");
});

test("los tubos elegidos se conservan al abrir otra canción", async () => {
  await elegir(crear("Primera"));
  estado().cambiarTubo(60, { nombre: "C" });
  estado().cambiarTubo(60, { color: "#000000" });
  const elegido = { ...tubo, nombre: "C", color: "#000000" };
  expect(escena().tubos).toEqual([elegido]);
  const segunda = crear("Segunda");
  await elegir(segunda);
  expect(escena().tubos).toEqual([elegido]);
  estado().cambiarTitulo("Otro");
  estado().restaurarTubos();
  expect(escena()).toEqual({ ...segunda.escena, titulo: "Otro" });
});

test("cerrar el diálogo no cambia nada", async () => {
  await elegir(crear("Primera"));
  const { proyecto, reproductor } = estado();
  publicar({ abrir_proyecto: () => bien({ job_id: null }) });
  await estado().abrirProyecto();
  expect(estado()).toMatchObject({ proyecto, abriendo: false, trabajo: null, error: null });
  expect(estado().reproductor).toBe(reproductor);
});

test("si falla el archivo o su audio, sigue abierta la canción anterior", async () => {
  await elegir(crear("Primera"));
  const { proyecto, reproductor } = estado();
  const error = { codigo: "audio_danado", mensaje: "Está dañado.", solucion: "Busca otra copia." };
  publicar({
    importar_cancion,
    consultar_trabajo: () => bien(trabajo({ estado: "error", error })),
  });
  await estado().crear(...NUEVO);
  expect(estado()).toMatchObject({ proyecto, error, abriendo: false });

  vi.spyOn(console, "error").mockImplementation(() => {});
  vi.stubGlobal("fetch", async () => new Response(null, { status: 404 }));
  await elegir(crear("Segunda"));
  expect(estado()).toMatchObject({ proyecto, titulo: "Primera", abriendo: false });
  expect(estado().error?.codigo).toBe("audio_no_disponible");
  expect(estado().reproductor).toBe(reproductor);
});

test("se puede cancelar", async () => {
  let cancelado = false;
  publicar({
    importar_cancion,
    consultar_trabajo: () => bien(trabajo({ estado: cancelado ? "cancelado" : "en_curso" })),
    cancelar_trabajo: () => {
      cancelado = true;
      return bien(trabajo({}));
    },
  });
  const apertura = estado().crear(...NUEVO);
  await expect.poll(() => estado().trabajo).not.toBeNull();
  await estado().cancelar();
  await apertura;
  expect(estado()).toMatchObject({ proyecto: null, abriendo: false, error: null });
  expect(estado().trabajo?.estado).toBe("cancelado");
});
