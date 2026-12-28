import { beforeEach, expect, test, vi } from "vitest";
import { ContextoSimulado } from "../audio/contexto.prueba";
import type { MidiLeido, Nota, NotasMidi, PistaMidi, Proyecto } from "../puente/contratos";
import { bien, NUEVO, publicar, trabajo } from "../puente/puente.prueba";
import { usarMidi } from "./midi";
import { leerNotas, usarNotas } from "./notas";
import { usarProyecto } from "./proyecto";

const escena = { titulo: "Mía", duracion: 60, tubos: [], golpes: [], pulsos: [], compases: [] };
// Un segundo por negra, y un pulso de audio antes del compás 1.
const proyecto: Proyecto = {
  cancion: { nombre: "Mía", audio: "http://x/medios/1", duracion: 60, sha256: "ab" },
  onda: { direccion: "http://x/medios/onda", tramos_por_segundo: 200 },
  deteccion: null,
  partitura: {
    ritmo: { negras_por_minuto: 60, numerador: 4, denominador: 4, compas_1: 1, margen: 0.001 },
    notas: [],
  },
  escena,
};
const nota = (tick: number, midi: number, duracion = 480): Nota => ({ tick, midi, duracion });
const ficha = (cambios: Partial<PistaMidi> = {}): PistaMidi => ({
  nombre: "Voz",
  canal: null,
  notas: 3,
  percusion: 0,
  grave: 60,
  agudo: 64,
  cabe: true,
  ...cambios,
});
const leido: MidiLeido = {
  id: "m",
  nombre: "canción.mid",
  pistas: [ficha({ notas: 0, percusion: 4 }), ficha({ notas: 9999, cabe: false }), ficha(), ficha()],
  maximo: 5000,
  tempos: 1,
  compases: ["4/4"],
};
const SIN_CAMBIOS = { percusion: 0, repetidas: 0, sin_final: 0, ajustadas: 0 };
const pista = (...notas: Nota[]): NotasMidi => ({ ...SIN_CAMBIOS, notas });
const estado = () => usarMidi.getState();

const importarMidi = vi.fn();
const leerPista = vi.fn();
const exportar = vi.fn();
const consultar = vi.fn();

beforeEach(async () => {
  usarProyecto.setState(usarProyecto.getInitialState(), true);
  usarNotas.setState(usarNotas.getInitialState(), true);
  usarMidi.setState(usarMidi.getInitialState(), true);
  vi.stubGlobal("AudioContext", ContextoSimulado);
  vi.stubGlobal("fetch", async () => new Response(new ArrayBuffer(8)));
  importarMidi.mockReset().mockImplementation(() => bien({ job_id: "midi" }));
  leerPista.mockReset().mockImplementation(() => bien(pista(nota(0, 60), nota(480, 62))));
  exportar.mockReset();
  consultar.mockReset().mockImplementation((id: string) =>
    bien(trabajo({ estado: "completado", resultado: id === "midi" ? leido : proyecto })),
  );
  publicar({
    importar_cancion: () => bien({ job_id: "1" }),
    consultar_trabajo: consultar,
    componer_escena: () => bien(escena),
    importar_midi: importarMidi,
    leer_pista_midi: leerPista,
    elegir_destino_midi: () => bien({ destino: { id: "d", ruta: "C:\\x.mid" } }),
    exportar_midi: exportar,
  });
  await usarProyecto.getState().crear(...NUEVO);
});

test("propone la primera pista que se puede importar y no toca nada hasta que se decide", async () => {
  await estado().elegirArchivo();
  expect(estado()).toMatchObject({ ocupado: null, leido, elegida: 2 });
  expect(leerPista).toHaveBeenCalledWith("m", 2);
  expect(leerNotas()).toEqual([]);
  estado().cerrar();
  expect(estado().leido).toBeNull();
  expect(usarNotas.getState().pasado).toEqual([]);
});

test("sustituir quita las que había, y un solo «Deshacer» las devuelve", async () => {
  usarNotas.getState().escribir(960, 70);
  const antes = leerNotas();
  await estado().elegirArchivo();
  estado().importar("sustituir");
  expect(leerNotas()).toEqual([nota(0, 60), nota(480, 62)]);
  expect(usarNotas.getState().seleccion.size).toBe(2);
  expect(estado()).toMatchObject({ leido: null, importado: { notas: 2, archivo: "canción.mid" } });
  usarNotas.getState().deshacer();
  expect(leerNotas()).toEqual(antes);
  // Lo que se decía de ellas ya no vale.
  expect(estado().importado).toBeNull();
});

test("añadir conserva las que había y cuenta las que coinciden", async () => {
  usarNotas.getState().escribir(480, 62);
  usarNotas.getState().escribir(960, 70);
  const antes = leerNotas();
  await estado().elegirArchivo();
  estado().importar("anadir");
  expect(leerNotas()).toEqual([nota(0, 60), nota(480, 62), nota(960, 70)]);
  expect(estado().importado?.cambios.pisadas).toBe(1);
  usarNotas.getState().deshacer();
  expect(leerNotas()).toEqual(antes);
});

test("con la canción transportada suenan en la altura del archivo", async () => {
  usarProyecto.getState().ponerTono(5);
  await estado().elegirArchivo();
  estado().importar("sustituir");
  expect(leerNotas().map(({ midi }) => midi + 5)).toEqual([60, 62]);
});

test("cuenta las que no caben en la canción o en el piano", async () => {
  const fuera = [nota(-481, 60), nota(28_320, 60), nota(1e18, 60), nota(0, 20), nota(0, 109)];
  const dentro = [nota(-480, 60), nota(0, 21), nota(0, 108), nota(28_319, 60)];
  leerPista.mockImplementation(() => bien({ ...pista(...fuera, ...dentro), percusion: 3 }));
  await estado().elegirArchivo();
  estado().importar("sustituir");
  expect(leerNotas()).toHaveLength(4);
  expect(estado().importado).toMatchObject({
    notas: 4,
    cambios: { fuera_de_la_cancion: 3, fuera_del_piano: 2, percusion: 3 },
  });
});

test("si ninguna cabe, no se quitan las que hay", async () => {
  usarNotas.getState().escribir(960, 70);
  const antes = leerNotas();
  leerPista.mockImplementation(() => bien(pista(nota(0, 5))));
  await estado().elegirArchivo();
  estado().importar("sustituir");
  expect(leerNotas()).toBe(antes);
  expect(estado().leido).toBe(leido);
});

test("un archivo dañado da su mensaje y no cambia nada", async () => {
  usarNotas.getState().escribir(960, 70);
  const antes = usarProyecto.getState();
  const error = { codigo: "midi_danado", mensaje: "Está dañado.", solucion: "Prueba otra." };
  consultar.mockImplementation(() => bien(trabajo({ estado: "error", error })));
  await estado().elegirArchivo();
  expect(estado()).toMatchObject({ error, leido: null, ocupado: null });
  expect(usarProyecto.getState().proyecto?.partitura).toBe(antes.proyecto?.partitura);
  expect(usarNotas.getState().pasado).toHaveLength(1);
});

test("si llegan dos pistas desordenadas vale la última elegida", async () => {
  await estado().elegirArchivo();
  const respuestas: (() => void)[] = [];
  leerPista.mockImplementation(
    (_: string, i: number) =>
      new Promise((seguir) => respuestas.push(() => seguir(bien(pista(nota(i, 60)))))),
  );
  const dos = estado().elegirPista(2);
  const tres = estado().elegirPista(3);
  await vi.waitFor(() => expect(respuestas).toHaveLength(2));
  respuestas[1]!();
  respuestas[0]!();
  await Promise.all([dos, tres]);
  expect(estado().pista?.notas).toEqual([nota(3, 60)]);
});

test("lo que se lee con otra canción abierta no se enseña", async () => {
  let seguir = (_: unknown) => {};
  importarMidi.mockImplementation(() => new Promise((lista) => (seguir = lista)));
  const leyendo = estado().elegirArchivo();
  await vi.waitFor(() => expect(importarMidi).toHaveBeenCalled());
  await usarProyecto.getState().crear(...NUEVO);
  seguir(await bien({ job_id: "midi" }));
  await leyendo;
  expect(estado()).toMatchObject({ leido: null, ocupado: null, error: null });
});

test("exporta las notas de ahora con el tono que se oye", async () => {
  const guardado = { ruta: "C:\\x.mid", notas: 1, fuera: 0, compases_previos: 0 };
  exportar.mockImplementation(() => bien(guardado));
  usarProyecto.getState().ponerTono(2);
  usarNotas.getState().escribir(0, 62);
  await estado().exportar();
  const { partitura } = usarProyecto.getState().proyecto!;
  expect(exportar).toHaveBeenCalledWith("Mía", partitura, 2, "d");
  expect(partitura.notas).toEqual([nota(0, 60)]);
  expect(estado().exportado).toEqual(guardado);
});
