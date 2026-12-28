import { beforeEach, expect, test, vi } from "vitest";
import { ContextoSimulado } from "../audio/contexto.prueba";
import { Reproductor } from "../audio/reproductor";
import type { ApiPuente, Escena, Partitura, Proyecto, Ritmo } from "../puente/contratos";
import { bien, NUEVO, publicar, trabajo } from "../puente/puente.prueba";
import { mismoRitmo, moverCompas1, multiplicarTempo } from "../ritmo/cuentas";
import { usarProyecto } from "./proyecto";
import { usarRitmo } from "./ritmo";

const escena: Escena = {
  titulo: "Mía", duracion: 60, tubos: [], golpes: [], pulsos: [], compases: [],
};
const proyecto: Proyecto = {
  cancion: { nombre: "Mía", audio: "http://x/medios/1", duracion: 60, sha256: "ab" },
  onda: { direccion: "http://x/medios/onda", tramos_por_segundo: 200 },
  partitura: { ritmo: null, notas: [] },
  deteccion: null,
  escena,
};
const estado = () => usarRitmo.getState();
const ritmo = () => usarProyecto.getState().proyecto!.partitura.ritmo;
/** Una escena reconocible: un solo pulso, en el compás 1. */
const componer = (_: string, __: number, { ritmo }: Partitura) =>
  bien({ ...escena, pulsos: [{ t: ritmo!.compas_1, numero: 1 }] });

const abrir = async (api: Partial<ApiPuente> = {}, abierto = proyecto) => {
  publicar({
    importar_cancion: () => bien({ job_id: "1" }),
    consultar_trabajo: () => bien(trabajo({ estado: "completado", resultado: abierto })),
    componer_escena: componer,
    ...api,
  });
  await usarProyecto.getState().crear(...NUEVO);
};

beforeEach(async () => {
  vi.restoreAllMocks();
  usarProyecto.setState(usarProyecto.getInitialState(), true);
  usarRitmo.setState(usarRitmo.getInitialState(), true);
  vi.stubGlobal("AudioContext", ContextoSimulado);
  vi.stubGlobal("fetch", async () => new Response(new ArrayBuffer(8)));
  await abrir();
});

test("el compás y el compás 1 se pueden elegir antes que el tempo", async () => {
  estado().elegirCompas({ numerador: 6, denominador: 8 });
  estado().marcarPrimero(1.25);
  expect(ritmo()).toBeNull();
  expect(estado().escribirTempo("60")).toBe(true);
  expect(ritmo()).toEqual({
    numerador: 6, denominador: 8, compas_1: 1.25, negras_por_minuto: 90, margen: 0.5 / 60,
  });
  await vi.waitFor(() => expect(usarProyecto.getState().escena!.pulsos).toHaveLength(1));
});

test("marcar el ritmo da el tempo a partir de la cuarta pulsación", () => {
  for (const instante of [0, 500, 1000]) estado().pulsar(instante);
  expect(ritmo()).toBeNull();
  estado().pulsar(1500);
  expect(ritmo()).toMatchObject({ negras_por_minuto: 120, margen: 0.015 });
});

test("al cambiar de compás se conserva la velocidad del pulso", () => {
  estado().escribirTempo("100");
  estado().elegirCompas({ numerador: 6, denominador: 8 });
  expect(ritmo()).toMatchObject({ negras_por_minuto: 150, numerador: 6 });
  estado().elegirCompas({ numerador: 3, denominador: 4 });
  expect(ritmo()).toMatchObject({ negras_por_minuto: 100, numerador: 3 });
});

test("otro compás ajusta el tempo, y si no encaja se explica y no cambia nada", async () => {
  estado().escribirTempo("120");
  const antes = ritmo()!;
  const ajustado: Ritmo = { ...antes, negras_por_minuto: 119.5, margen: 0.001 };
  await abrirApi({ ajustar_tempo: () => bien(ajustado) });
  await estado().marcarOtro(40);
  expect(ritmo()).toEqual(ajustado);
  const error = { codigo: "x", mensaje: "No encaja.", solucion: "Comprueba." };
  await abrirApi({ ajustar_tempo: async () => ({ ok: false, datos: null, error }) });
  await estado().marcarOtro(41);
  expect(estado().error).toEqual(error);
  expect(ritmo()).toEqual(ajustado);
});

/** Cambia el backend sin abrir otra canción. */
async function abrirApi(api: Partial<ApiPuente>) {
  publicar({ componer_escena: componer, ...api });
}

test("si las respuestas llegan desordenadas, vale la del último ritmo", async () => {
  const soltar: (() => void)[] = [];
  await abrirApi({
    componer_escena: async (...datos) => {
      await new Promise<void>((seguir) => soltar.push(seguir));
      return componer(datos[0], datos[1], datos[2]);
    },
  });
  estado().escribirTempo("100");
  estado().marcarPrimero(2);
  await vi.waitFor(() => expect(soltar).toHaveLength(2));
  soltar[1]!();
  await vi.waitFor(() => expect(usarProyecto.getState().escena!.pulsos[0]?.t).toBe(2));
  soltar[0]!();
  await new Promise((seguir) => setTimeout(seguir, 5));
  expect(usarProyecto.getState().escena!.pulsos[0]!.t).toBe(2);
});

test("el metrónomo sigue a los pulsos, se calla al quitarlo y vale para otra canción", async () => {
  const poner = vi.spyOn(Reproductor.prototype, "ponerPulsos");
  estado().escribirTempo("100");
  estado().marcarPrimero(3);
  estado().ponerMetronomo(true);
  await vi.waitFor(() => expect(poner).toHaveBeenLastCalledWith([{ t: 3, numero: 1 }]));
  estado().ponerMetronomo(false);
  expect(poner).toHaveBeenLastCalledWith([]);
  estado().ponerMetronomo(true);
  const conRitmo: Ritmo = {
    negras_por_minuto: 80, numerador: 3, denominador: 4, compas_1: 1, margen: 0.001,
  };
  const pulsos = [{ t: 1, numero: 1 }];
  const partitura = { ritmo: conRitmo, notas: [] };
  await abrir({}, { ...proyecto, partitura, escena: { ...escena, pulsos } });
  expect(poner).toHaveBeenLastCalledWith(pulsos);
  expect(estado().preparado).toEqual({ numerador: 3, denominador: 4, compas_1: 1 });
});

const detectado: Ritmo = {
  negras_por_minuto: 94, numerador: 4, denominador: 4, compas_1: 0.5, margen: 0.0001,
};
const conDeteccion: Proyecto = {
  ...proyecto, partitura: { ritmo: detectado, notas: [] }, deteccion: "encontrado",
};

test("el ritmo detectado se puede corregir y volver a él", async () => {
  await abrir({}, conDeteccion);
  expect(estado().detectado).toEqual(detectado);
  estado().corregir(multiplicarTempo(ritmo()!, 2)!);
  estado().corregir(moverCompas1(ritmo()!, 1, 60)!);
  expect(ritmo()!.negras_por_minuto).toBe(188);
  expect(ritmo()!.compas_1).toBeCloseTo(0.5 + 60 / 188);
  expect(mismoRitmo(ritmo()!, detectado)).toBe(false);
  estado().corregir(estado().detectado!);
  expect(ritmo()).toEqual(detectado);
});

test("al abrir otra cosa se olvida el ritmo detectado", async () => {
  await abrir({}, conDeteccion);
  await abrir();
  expect(estado().detectado).toBeNull();
  expect(estado().preparado.compas_1).toBe(0);
});

test("las correcciones no se salen de lo que se admite", () => {
  expect(multiplicarTempo({ ...detectado, negras_por_minuto: 160 }, 2)).toBeNull();
  expect(multiplicarTempo({ ...detectado, negras_por_minuto: 39 }, 0.5)).toBeNull();
  expect(moverCompas1(detectado, -1, 60)).toBeNull();
  expect(moverCompas1({ ...detectado, compas_1: 59.9 }, 1, 60)).toBeNull();
  // En 6/8 el pulso es la negra con puntillo.
  const compuesto = { ...detectado, negras_por_minuto: 90, numerador: 6, denominador: 8 };
  expect(moverCompas1(compuesto, 1, 60)!.compas_1).toBeCloseTo(1.5);
});
