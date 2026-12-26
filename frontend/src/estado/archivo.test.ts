import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { ContextoSimulado } from "../audio/contexto.prueba";
import type { ApiPuente, ProyectoAbierto } from "../puente/contratos";
import { bien, publicar, trabajo } from "../puente/puente.prueba";
import { atenderCierre, ESPERA_COPIA, leerContenido, usarArchivo } from "./archivo";
import { usarProyecto } from "./proyecto";
import { usarReproduccion } from "./reproduccion";
import { usarTransporte } from "./transporte";

const tubo = { midi: 60, nombre: "Do", color: "#e53935", longitud: 1 };
const ritmo = {
  negras_por_minuto: 60, numerador: 4, denominador: 4, compas_1: 1, margen: 0.001,
};
const escena = { titulo: "Mía", duracion: 60, tubos: [tubo], golpes: [], pulsos: [], compases: [] };
const proyecto = {
  cancion: { nombre: "Mía", audio: "http://x/medios/1", duracion: 60, sha256: "ab" },
  onda: { direccion: "http://x/medios/onda", tramos_por_segundo: 200 },
  partitura: { ritmo, notas: [] },
  deteccion: null,
  escena,
};
const imagen = { id: "f", nombre: "foto.jpg", velo: 0.4 };
const abierto: ProyectoAbierto = {
  proyecto,
  contenido: {
    titulo: "Mía",
    partitura: proyecto.partitura,
    tono: { semitonos: 2, variante: "r2", se_oye: true },
    tubos: [{ midi: 60, nombre: "C", color: null }],
    ajustes: { anticipacion: 3, fondo: "blanco" },
    instrumento: { tubos: [60, 61, 62] },
    imagen,
  },
  transporte: { audio: "http://x/medios/2", duracion: 60, semitonos: 2, variante: "r2" },
  archivo: { id: "a", ruta: "C:\\Mío.tubos" },
  imagen: { id: "f", nombre: "foto.jpg", direccion: "http://x/medios/foto", animada: false },
  aviso: null,
};
const estado = () => usarArchivo.getState();
let api: ApiPuente;

function preparar(otras: Partial<ApiPuente> = {}) {
  const resultados = { cancion: proyecto, proyecto: abierto, guardar: { ruta: "x", tamano: 1 } };
  publicar({
    importar_cancion: () => bien({ job_id: "cancion" }),
    abrir_proyecto: () => bien({ job_id: "proyecto" }),
    recuperar_copia: () => bien({ job_id: "proyecto" }),
    guardar_proyecto: vi.fn(() => bien({ job_id: "guardar" })),
    elegir_archivo_proyecto: vi.fn(() => bien({ destino: { id: "b", ruta: "C:\\Otro.tubos" } })),
    guardar_copia: vi.fn(() => bien({})),
    anunciar_cambios: vi.fn(() => bien({})),
    descartar_copia: vi.fn(() => bien({})),
    cerrar_ventana: vi.fn(() => bien({})),
    componer_escena: () => bien(escena),
    consultar_trabajo: (id) =>
      bien(trabajo({ estado: "completado", resultado: resultados[id as "cancion"] })),
    ...otras,
  });
  api = window.pywebview!.api! as ApiPuente;
}

const asentar = () => new Promise((seguir) => setTimeout(seguir, 0));

beforeEach(async () => {
  vi.stubGlobal("AudioContext", ContextoSimulado);
  vi.stubGlobal("fetch", async () => new Response(new ArrayBuffer(8)));
  vi.stubGlobal("createImageBitmap", async () => ({ width: 4, height: 3 }));
  preparar();
  usarProyecto.setState({ aspecto: {} });
  usarProyecto.getState().vaciar();
  await usarProyecto.getState().elegirCancion();
  await asentar();
  vi.clearAllMocks();
});
afterEach(() => vi.useRealTimers());

test("al abrir un proyecto vuelve todo lo que se guardó, y no hay nada sin guardar", async () => {
  await usarProyecto.getState().abrirProyecto();
  await asentar();
  expect(leerContenido()).toEqual(abierto.contenido);
  expect(usarProyecto.getState()).toMatchObject({ semitonos: 2, aspecto: { 60: { nombre: "C" } } });
  expect(usarProyecto.getState().escena!.tubos[0]!.nombre).toBe("C");
  expect(usarTransporte.getState()).toMatchObject({ version: "transportada", semitonos: 2 });
  expect(usarReproduccion.getState().ajustes).toMatchObject({ anticipacion: 3, fondo: "blanco" });
  expect(estado()).toMatchObject({ archivo: abierto.archivo, sinGuardar: false });
});

test("si falta su imagen se avisa, y lo demás se abre igual y está guardado", async () => {
  const aviso = { codigo: "x", mensaje: "Sin su imagen.", solucion: "Vuelve a elegirla." };
  const contenido = { ...abierto.contenido, imagen: null };
  const sinImagen = { ...abierto, contenido, imagen: null, aviso };
  preparar({ consultar_trabajo: () => bien(trabajo({ estado: "completado", resultado: sinImagen })) });
  await usarProyecto.getState().abrirProyecto();
  await asentar();
  expect(usarProyecto.getState()).toMatchObject({ imagen: null, aviso, error: null });
  expect(leerContenido()).toEqual(contenido);
  expect(estado().sinGuardar).toBe(false);
});

test("si no llega la imagen del proyecto, se abre lo demás", async () => {
  vi.spyOn(console, "error").mockImplementation(() => {});
  vi.stubGlobal("createImageBitmap", async () => Promise.reject(new Error("dañada")));
  await usarProyecto.getState().abrirProyecto();
  expect(usarProyecto.getState()).toMatchObject({
    imagen: null, aviso: { codigo: "imagen_no_disponible" }, titulo: "Mía",
  });
  vi.restoreAllMocks();
});

test("poner, ajustar y quitar la imagen cuentan como cambios", async () => {
  await usarProyecto.getState().abrirProyecto();
  await asentar();
  const { imagen: puesta, ponerImagen } = usarProyecto.getState();
  for (const otra of [null, { ...puesta!, velo: 0.5 }, { ...puesta!, id: "g" }]) {
    ponerImagen(otra);
    await asentar();
    expect(estado().sinGuardar).toBe(true);
    ponerImagen(puesta);
    await asentar();
    expect(estado().sinGuardar).toBe(false);
  }
});

test("sabe si hay algo sin guardar, también al volver atrás", async () => {
  expect(estado().sinGuardar).toBe(false);
  for (const cambiar of [
    (otro: boolean) => usarProyecto.getState().cambiarTitulo(otro ? "Otro" : "Mía"),
    (otro: boolean) => usarReproduccion.getState().ajustar({ fondo: otro ? "blanco" : "oscuro" }),
    (otro: boolean) =>
      usarProyecto
        .getState()
        .cambiarPartitura({ notas: otro ? [{ tick: 0, duracion: 1, midi: 60 }] : [] }),
  ]) {
    usarReproduccion.getState().ajustar({ fondo: "oscuro" });
    usarProyecto.getState().vaciar();
    await usarProyecto.getState().elegirCancion();
    await asentar();
    cambiar(true);
    await asentar();
    expect(estado().sinGuardar).toBe(true);
    expect(api.anunciar_cambios).toHaveBeenLastCalledWith(true);
    cambiar(false);
    await asentar();
    expect(estado().sinGuardar).toBe(false);
    expect(api.anunciar_cambios).toHaveBeenLastCalledWith(false);
  }
});

test("la primera vez pregunta dónde, y después guarda en el mismo sitio", async () => {
  usarProyecto.getState().cambiarTitulo("Uno");
  expect(await estado().guardar()).toBe(true);
  expect(estado()).toMatchObject({ archivo: { id: "b" }, sinGuardar: false, guardando: false });
  usarProyecto.getState().cambiarTitulo("Dos");
  await estado().guardar();
  expect(api.elegir_archivo_proyecto).toHaveBeenCalledOnce();
  expect(api.guardar_proyecto).toHaveBeenLastCalledWith(
    "http://x/medios/1", "b", expect.objectContaining({ titulo: "Dos" }),
  );
  await estado().guardarComo();
  expect(api.elegir_archivo_proyecto).toHaveBeenCalledTimes(2);
});

test("lo que se cambia mientras se guarda sigue sin guardar", async () => {
  usarProyecto.getState().cambiarTitulo("Uno");
  const guardando = estado().guardar();
  await vi.waitFor(() => expect(api.guardar_proyecto).toHaveBeenCalled());
  usarProyecto.getState().cambiarTitulo("Dos");
  await guardando;
  await asentar();
  expect(estado().sinGuardar).toBe(true);
});

test("si falla o se cierra el diálogo, sigue sin guardar", async () => {
  const error = { codigo: "x", mensaje: "No.", solucion: "Repite." };
  preparar({ consultar_trabajo: () => bien(trabajo({ estado: "error", error })) });
  usarProyecto.getState().cambiarTitulo("Uno");
  expect(await estado().guardar()).toBe(false);
  expect(estado()).toMatchObject({ error, sinGuardar: true, archivo: null });
  preparar({ elegir_archivo_proyecto: () => bien({ destino: null }) });
  expect(await estado().guardar()).toBe(false);
  expect(estado()).toMatchObject({ error: null, sinGuardar: true, guardando: false });
});

test("antes de quitar algo sin guardar, pregunta", async () => {
  const accion = vi.fn();
  estado().conPermiso(accion);
  expect(accion).toHaveBeenCalledOnce();
  usarProyecto.getState().cambiarTitulo("Uno");
  await asentar();
  estado().conPermiso(accion);
  expect(accion).toHaveBeenCalledOnce();
  await estado().responder("seguir");
  expect(estado().pendiente).toBeNull();
  expect(accion).toHaveBeenCalledOnce();
  estado().conPermiso(accion);
  await estado().responder("no_guardar");
  expect(accion).toHaveBeenCalledTimes(2);
  expect(api.guardar_proyecto).not.toHaveBeenCalled();
  // Si al guardar se arrepiente, no se quita nada.
  preparar({ elegir_archivo_proyecto: () => bien({ destino: null }) });
  estado().conPermiso(accion);
  await estado().responder("guardar");
  expect(accion).toHaveBeenCalledTimes(2);
  preparar();
  estado().conPermiso(accion);
  await estado().responder("guardar");
  expect(accion).toHaveBeenCalledTimes(3);
  expect(estado().sinGuardar).toBe(false);
});

test("al cerrar la ventana hace la copia y pregunta", async () => {
  const dejar = atenderCierre();
  usarProyecto.getState().cambiarTitulo("Uno");
  await asentar();
  window.dispatchEvent(new Event("cerrar"));
  await asentar();
  expect(api.guardar_copia).toHaveBeenCalledOnce();
  await estado().responder("seguir");
  await asentar();
  // Python sabe que ha de volver a preguntar.
  expect(api.anunciar_cambios).toHaveBeenLastCalledWith(true);
  expect(api.cerrar_ventana).not.toHaveBeenCalled();
  window.dispatchEvent(new Event("cerrar"));
  await estado().responder("no_guardar");
  expect(api.cerrar_ventana).toHaveBeenCalledOnce();
  dejar();
});

test("la copia se hace a los pocos segundos del primer cambio, y solo si hay algo nuevo", async () => {
  vi.useFakeTimers();
  for (let i = 0; i < 10; i++) {
    // Sin parar de cambiar cosas, también se hace.
    usarProyecto.getState().cambiarTitulo(`Título ${i}`);
    await vi.advanceTimersByTimeAsync(ESPERA_COPIA / 5);
  }
  expect(vi.mocked(api.guardar_copia).mock.calls.length).toBeGreaterThanOrEqual(1);
  await vi.advanceTimersByTimeAsync(ESPERA_COPIA);
  expect(api.guardar_copia).toHaveBeenLastCalledWith(
    "http://x/medios/1", "", expect.objectContaining({ titulo: "Título 9" }),
  );
  const hechas = vi.mocked(api.guardar_copia).mock.calls.length;
  await vi.advanceTimersByTimeAsync(ESPERA_COPIA * 5);
  expect(api.guardar_copia).toHaveBeenCalledTimes(hechas);
});

test("lo recuperado está sin guardar, y la copia vieja se borra cuando ya hay otra", async () => {
  usarArchivo.setState({ copia: { titulo: "Mía", ruta: null, fecha: 1 } });
  estado().recuperar();
  await vi.waitFor(() => expect(estado().copia).toBeNull());
  expect(estado()).toMatchObject({ sinGuardar: true, archivo: abierto.archivo });
  const [copiada, borrada] = [api.guardar_copia, api.descartar_copia].map(
    (funcion) => vi.mocked(funcion).mock.invocationCallOrder[0]!,
  );
  expect(copiada).toBeLessThan(borrada!);
});

test("si no se puede copiar lo recuperado, la copia vieja se conserva", async () => {
  const error = { codigo: "copia_no_guardada", mensaje: "No.", solucion: "Guarda." };
  preparar({ guardar_copia: async () => ({ ok: false, datos: null, error }) });
  usarArchivo.setState({ copia: { titulo: "Mía", ruta: null, fecha: 1 } });
  estado().recuperar();
  await vi.waitFor(() => expect(estado().errorCopia).toEqual(error));
  expect(api.descartar_copia).not.toHaveBeenCalled();
  expect(estado().copia).not.toBeNull();
});
