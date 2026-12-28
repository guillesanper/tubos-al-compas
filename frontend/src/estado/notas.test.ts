import { beforeEach, expect, test, vi } from "vitest";
import { ContextoSimulado } from "../audio/contexto.prueba";
import type { Nota, Proyecto } from "../puente/contratos";
import { bien, NUEVO, publicar, trabajo } from "../puente/puente.prueba";
import { leerNotas, usarNotas } from "./notas";
import { escenaAlDia, usarProyecto } from "./proyecto";
import { contarLasQueCaben } from "./tonos";
import { LOS_OCHO } from "./tubos";

const escena = { titulo: "Mía", duracion: 60, tubos: [], golpes: [], pulsos: [], compases: [] };
// Un segundo por negra: con la canción de 60 s, la última empieza en el tick 28799.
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
const OCHO = { tubos: LOS_OCHO };
const nota = (tick: number, midi: number, duracion = 480): Nota => ({ tick, midi, duracion });
const estado = () => usarNotas.getState();
const componer = vi.fn(() => bien(escena));

const abrir = async () => {
  await usarProyecto.getState().crear(...NUEVO);
};

beforeEach(async () => {
  usarProyecto.setState(usarProyecto.getInitialState(), true);
  usarNotas.setState(usarNotas.getInitialState(), true);
  vi.stubGlobal("AudioContext", ContextoSimulado);
  vi.stubGlobal("fetch", async () => new Response(new ArrayBuffer(8)));
  publicar({
    importar_cancion: () => bien({ job_id: "1" }),
    consultar_trabajo: () => bien(trabajo({ estado: "completado", resultado: proyecto })),
    componer_escena: componer,
  });
  componer.mockClear();
  await abrir();
});

test("deshacer hasta el principio y rehacer deja las mismas notas", async () => {
  let semilla = 7;
  const azar = (hasta: number) => {
    semilla = (semilla * 16807) % 2147483647;
    return semilla % hasta;
  };
  const acciones = [
    () => estado().escribir(azar(50) * 480, 50 + azar(30)),
    () => estado().escribir(azar(50) * 480, 50 + azar(30)),
    () => estado().elegir(leerNotas().filter(() => azar(3) === 0)),
    () => estado().mover(azar(5) - 2, azar(9) - 4),
    () => estado().alargar(azar(5) - 2),
    () => estado().duplicar(),
    () => estado().copiar(),
    () => estado().pegar(),
    () => azar(4) === 0 && estado().borrar(),
  ];
  const historia = [leerNotas()];
  for (let i = 0; i < 1000; i++) {
    acciones[azar(acciones.length)]!();
    if (leerNotas() !== historia.at(-1)) historia.push(leerNotas());
  }
  expect(historia.length).toBeGreaterThan(200);
  expect(leerNotas().length).toBeGreaterThan(5);
  for (const antes of historia.slice(0, -1).toReversed()) {
    estado().deshacer();
    expect(leerNotas()).toEqual(antes);
  }
  estado().deshacer();
  expect(leerNotas()).toEqual([]);
  for (const despues of historia.slice(1)) {
    estado().rehacer();
    expect(leerNotas()).toEqual(despues);
  }
  expect(estado().futuro).toEqual([]);
  // La escena que se pidió la última es la de estas notas.
  await escenaAlDia();
  expect(componer).toHaveBeenLastCalledWith("Mía", 60, usarProyecto.getState().proyecto!.partitura, 0, OCHO);
});

test("un cambio nuevo quita lo que se podía rehacer, y elegir no cuenta como cambio", () => {
  estado().escribir(0, 60);
  estado().escribir(480, 62);
  estado().deshacer();
  estado().elegirTodo();
  expect(estado().futuro).toHaveLength(1);
  estado().mover(0, 1);
  expect(estado().futuro).toHaveLength(0);
  expect(leerNotas()).toEqual([nota(0, 61)]);
});

test("se escribe tal como suena, y al volver al original la nota baja con la canción", async () => {
  usarProyecto.getState().ponerTono(2);
  estado().escribir(0, 67);
  expect(leerNotas()).toEqual([nota(0, 65)]);
  await escenaAlDia();
  expect(componer).toHaveBeenLastCalledWith("Mía", 60, expect.anything(), 2, OCHO);
  usarProyecto.getState().ponerTono(0);
  await escenaAlDia();
  const partitura = { ...proyecto.partitura, notas: [nota(0, 65)] };
  expect(componer).toHaveBeenLastCalledWith("Mía", 60, partitura, 0, OCHO);
});

test("no se escribe fuera de la canción, pero sí en la anacrusa", () => {
  estado().escribir(-480, 60);
  estado().escribir(-960, 60);
  estado().escribir(28_800, 60);
  expect(leerNotas()).toEqual([nota(-480, 60)]);
});

test("pegar varias veces pone las copias una detrás de otra", () => {
  estado().escribir(0, 60);
  estado().escribir(480, 64);
  estado().elegirTodo();
  estado().copiar();
  estado().ponerCelda({ tick: 1920, midi: 60 });
  estado().pegar();
  estado().pegar();
  expect(leerNotas().map(({ tick }) => tick)).toEqual([0, 480, 1920, 2400, 2880, 3360]);
});

test("el recuadro se mueve de línea en línea sin salirse", () => {
  estado().ponerCelda({ tick: 500, midi: 60 });
  estado().moverCelda(1);
  expect(estado().celda.tick).toBe(960);
  for (let i = 0; i < 9; i++) estado().moverCelda(-1);
  expect(estado().celda.tick).toBe(-480);
});

test("otra canción empieza sin nada que deshacer", async () => {
  estado().escribir(0, 60);
  await abrir();
  expect(estado().pasado).toEqual([]);
  estado().deshacer();
  expect(leerNotas()).toEqual([]);
});

test("cuenta las notas que no tienen tubo en el tono que se oye", () => {
  const notas = [nota(0, 60), nota(1, 61), nota(2, 62)];
  expect([0, 1, 5].map((semitonos) => contarLasQueCaben(notas, [60, 62], semitonos))).toEqual([2, 1, 0]);
});

test("se eligen las que no tienen tubo y se cambian de octava sin deformarse", () => {
  estado().escribir(0, 60);
  estado().escribir(480, 74);
  estado().escribir(960, 76);
  estado().elegirSinTubo();
  expect([...estado().seleccion].map(({ midi }) => midi)).toEqual([74, 76]);
  estado().cambiarOctava(-1);
  expect(leerNotas().map(({ midi }) => midi)).toEqual([60, 62, 64]);
  estado().deshacer();
  expect(leerNotas().map(({ midi }) => midi)).toEqual([60, 74, 76]);

  // Media octava no serviría: si una no cabe en el piano, no se mueve ninguna.
  estado().escribir(1440, 100);
  const antes = leerNotas();
  estado().elegir(antes);
  estado().cambiarOctava(1);
  expect(leerNotas()).toBe(antes);
});
