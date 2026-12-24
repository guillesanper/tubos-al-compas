import { beforeEach, expect, test, vi } from "vitest";
import { ContextoSimulado } from "../audio/contexto.prueba";
import { MARGEN } from "../audio/reproductor";
import { crearContexto } from "../motor-animacion/contexto.prueba";
import { dibujar } from "../motor-animacion/dibujar";
import type { Cancion } from "../puente/contratos";
import { bien, publicar, trabajo } from "../puente/puente.prueba";
import { leerPosicion, usarReproduccion } from "./reproduccion";

const cancion: Cancion = {
  audio: "http://127.0.0.1:1/clave/medios/1.wav",
  escena: {
    titulo: "Prueba",
    duracion: 8,
    tubos: [
      { midi: 60, nombre: "Do", color: "#e53935", longitud: 1 },
      { midi: 67, nombre: "Sol", color: "#1b7f3b", longitud: 0.667 },
    ],
    golpes: [0, 1, 1.5, 2.25, 3, 4, 5.5, 7].map((t, i) => ({ t, midi: i % 2 ? 67 : 60 })),
    pulsos: [0, 1, 2, 3, 4, 5, 6, 7].map((t) => ({ t, numero: (t % 4) + 1 })),
    compases: [
      { t: 0, numero: 1 },
      { t: 4, numero: 2 },
    ],
  },
};

const estado = () => usarReproduccion.getState();
const preparar = vi.fn(() => bien({ job_id: "1" }));
const descargar = vi.fn(async () => new Response(new ArrayBuffer(8)));

beforeEach(async () => {
  usarReproduccion.setState(usarReproduccion.getInitialState(), true);
  preparar.mockClear();
  descargar.mockClear();
  vi.stubGlobal("AudioContext", ContextoSimulado);
  vi.stubGlobal("fetch", descargar);
  publicar({
    preparar_demostracion: preparar,
    consultar_trabajo: () => bien(trabajo({ estado: "completado", resultado: cancion })),
  });
});

const esperar = (segundos: number) => {
  ContextoSimulado.ultimo.currentTime += segundos;
};

/** Lo que se ve ahora, como lista de órdenes de dibujo. */
function imagen(t = leerPosicion()) {
  const { contexto, ordenes } = crearContexto();
  dibujar(contexto, estado().escena!, t, estado().ajustes);
  return ordenes;
}

/** Reproduce desde el principio, con un fotograma en cada espera. */
function reproducirCon(esperas: number[]) {
  estado().detener();
  estado().reproducir();
  esperar(MARGEN);
  for (const espera of esperas) {
    esperar(espera);
    imagen();
  }
}

test("buscar un instante da la misma imagen que llegar a él reproduciendo", async () => {
  await estado().abrirDemostracion();
  const vistas = new Set<string>();
  // Un fotograma irregular cada vez, hasta pasar por caídas, golpes y destellos.
  for (const espera of [0.4, 1.7, 0.35, 1.13, 0.9, 1.6, 2.3]) {
    if (estado().marcha !== "en_marcha") estado().reproducir();
    esperar(espera);
    const t = leerPosicion();
    const reproduciendo = imagen();
    vistas.add(JSON.stringify(reproduciendo));

    estado().pausar();
    expect(imagen()).toEqual(reproduciendo);
    for (const rodeo of [8, -2, 3]) estado().buscar(rodeo);
    estado().buscar(t);
    expect(leerPosicion()).toBe(t);
    expect(imagen()).toEqual(reproduciendo);

    // También buscando con la canción en marcha.
    estado().reproducir();
    estado().buscar(6);
    estado().buscar(t);
    expect(imagen()).toEqual(reproduciendo);
  }
  expect(vistas.size).toBe(7);
});

test("la imagen no depende de los fotogramas que se hayan dibujado antes", async () => {
  await estado().abrirDemostracion();
  // Fracciones exactas en binario: la suma de las esperas no redondea.
  reproducirCon(Array.from({ length: 256 }, () => 1 / 64));
  const fluida = leerPosicion();
  reproducirCon([0.5, 3, 0.25, 0.25]);
  expect(leerPosicion()).toBeCloseTo(fluida, 9);
  expect(fluida).toBeCloseTo(2, 9);
});

test("empieza una anticipación antes, y detener vuelve ahí", async () => {
  await estado().abrirDemostracion();
  expect(leerPosicion()).toBe(-2);
  estado().ajustar({ anticipacion: 3 });
  expect(leerPosicion()).toBe(-3);
  estado().reproducir();
  esperar(5);
  expect(leerPosicion()).toBeCloseTo(2 - MARGEN);
  estado().detener();
  expect(leerPosicion()).toBe(-3);
});

test("pausar y seguir continúa en el mismo instante", async () => {
  await estado().abrirDemostracion();
  estado().ajustar({ latencia: 0.1 });
  estado().reproducir();
  esperar(5);
  estado().pausar();
  const t = leerPosicion();
  esperar(60);
  expect(leerPosicion()).toBe(t);
  estado().reproducir();
  expect(leerPosicion()).toBe(t);
  expect(ContextoSimulado.ultimo.arranques.at(-1)!.desplazamiento).toBe(t);
});

test("al llegar al final se queda ahí, y reproducir empieza de nuevo", async () => {
  await estado().abrirDemostracion();
  estado().reproducir();
  esperar(100);
  expect(leerPosicion()).toBe(8);
  estado().terminar();
  expect(leerPosicion()).toBe(8);
  estado().reproducir();
  expect(leerPosicion()).toBe(-2);
});

test("buscar no sale de la canción", async () => {
  await estado().abrirDemostracion();
  estado().buscar(50);
  expect(leerPosicion()).toBe(8);
  estado().buscar(-50);
  expect(leerPosicion()).toBe(-2);
  estado().ajustar({ anticipacion: 1 });
  expect(leerPosicion()).toBe(-1);
});

test("pide la demostración una sola vez, aunque falle el audio", async () => {
  vi.spyOn(console, "error").mockImplementation(() => {});
  descargar.mockResolvedValueOnce(new Response(null, { status: 404 }));
  await estado().abrirDemostracion();
  expect(estado().error?.codigo).toBe("audio_no_disponible");
  expect(estado().escena).toBeNull();

  await Promise.all([estado().abrirDemostracion(), estado().abrirDemostracion()]);
  await estado().abrirDemostracion();
  expect(estado().error).toBeNull();
  expect(estado().escena).toEqual(cancion.escena);
  expect(preparar).toHaveBeenCalledTimes(1);
  expect(descargar).toHaveBeenCalledTimes(2);
});

test("los nombres y colores cambian la escena, no la canción", async () => {
  await estado().abrirDemostracion();
  estado().cambiarTubo(60, { nombre: "C" });
  estado().cambiarTubo(60, { color: "#000000" });
  expect(estado().escena!.tubos[0]).toEqual({
    midi: 60,
    nombre: "C",
    color: "#000000",
    longitud: 1,
  });
  expect(estado().cancion!.escena.tubos[0]!.nombre).toBe("Do");
  estado().restaurarTubos();
  expect(estado().escena).toEqual(cancion.escena);
});
