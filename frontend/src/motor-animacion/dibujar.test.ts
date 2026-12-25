import { expect, test } from "vitest";
import type { Escena } from "../puente/contratos";
import { claridad, colorDeMarca, contraste, plastico } from "./color";
import { crearContexto, type Orden } from "./contexto.prueba";
import { hundimiento, tragado } from "./destello";
import { AJUSTES_INICIALES, dibujar } from "./dibujar";
import { calcularDisposicion } from "./disposicion";
import { CONTORNO, LETRA } from "./letra";
import { FONDOS, TEMAS } from "./temas";
import { bordeInferior, DURACION_DESTELLO } from "./tiempo";

const escena: Escena = {
  titulo: "Prueba",
  duracion: 8,
  tubos: [
    { midi: 60, nombre: "Do", color: "#e53935", longitud: 1 },
    { midi: 65, nombre: "Fa", color: "#9ccc65", longitud: 0.749 },
    { midi: 67, nombre: "Sol", color: "#1b7f3b", longitud: 0.667 },
    { midi: 72, nombre: "Do'", color: "#e53935", longitud: 0.5 },
  ],
  golpes: [
    { t: 2, midi: 60 },
    { t: 3, midi: 65 },
    { t: 3, midi: 67 },
    { t: 4, midi: 72 },
  ],
  pulsos: [0, 1, 2, 3, 4, 5, 6, 7].map((t) => ({ t, numero: (t % 4) + 1 })),
  compases: [
    { t: 0, numero: 1 },
    { t: 4, numero: 2 },
  ],
};

function ordenesEn(t: number, cambios: Partial<Escena> = {}, anticipacion = 2): Orden[] {
  const { contexto, ordenes } = crearContexto();
  dibujar(contexto, { ...escena, ...cambios }, t, { ...AJUSTES_INICIALES, anticipacion });
  return ordenes;
}

const textos = (ordenes: Orden[]) =>
  ordenes.filter((o) => o.nombre === "fillText").map((o) => o.args[0]);

test("el mismo instante da el mismo dibujo en cualquier orden", () => {
  const instantes = [-1, 0, 1.5, 2, 2.1, 3, 4.25, 8];
  const { contexto, ordenes } = crearContexto();
  const dibujarEn = (t: number) => {
    dibujar(contexto, escena, t, AJUSTES_INICIALES);
    return structuredClone(ordenes);
  };
  const seguidos = instantes.map(dibujarEn);
  const alReves = instantes.toReversed().map(dibujarEn).toReversed();
  expect(alReves).toEqual(seguidos);
});

test("no modifica la escena", () => {
  const copia = structuredClone(escena);
  ordenesEn(3);
  expect(escena).toEqual(copia);
});

/** Alturas a las que se colocan los bloques: su borde inferior. Los tubos van antes. */
const bloquesEn = (t: number, golpes: Escena["golpes"]) =>
  ordenesEn(t, { golpes })
    .filter((o) => o.nombre === "translate")
    .map((o) => Number(o.args[1]))
    .slice(-golpes.length);

test("en el instante del golpe el bloque llega justo a la boca de su tubo", () => {
  const { yGolpe, recorrido, yAparicion } = calcularDisposicion(1920, 1080, escena.tubos);
  const golpes = [{ t: 2, midi: 60 }];
  expect(bloquesEn(2, golpes)[0]).toBeCloseTo(yGolpe);
  expect(bloquesEn(0, golpes)[0]).toBeCloseTo(yAparicion);
  // Hasta entonces manda solo la fórmula, sin ningún añadido.
  expect(bloquesEn(1.3, golpes)[0]).toBeCloseTo(bordeInferior(2, 1.3, 2, yGolpe, recorrido));
});

test.each([1, 2, 5])("con anticipación %d, el tubo se traga el bloque entero", (anticipacion) => {
  const disposicion = calcularDisposicion(1920, 1080, escena.tubos);
  const { yGolpe, recorrido, altoBloque, radioBoca } = disposicion;
  const fin = 2 + DURACION_DESTELLO;
  const y =
    bordeInferior(2, fin, anticipacion, yGolpe, recorrido) +
    tragado(2, fin, anticipacion, disposicion);
  // El tubo ya ha vuelto a su sitio, y el bloque queda por debajo del borde de delante.
  expect(y - altoBloque).toBeGreaterThan(yGolpe + radioBoca);
  expect(tragado(2, 2, anticipacion, disposicion)).toBe(0);
});

test("el tubo cede con el golpe y vuelve a su sitio", () => {
  expect(hundimiento(0)).toBe(0);
  expect(hundimiento(1)).toBeCloseTo(0);
  expect(hundimiento(0.75)).toBeGreaterThan(10);
  expect(hundimiento(0.001)).toBeLessThan(0.1);
});

test("los tubos van seguidos y ocupan todo el ancho", () => {
  const ocho = Array.from({ length: 8 }, (_, i) => ({ ...escena.tubos[0]!, midi: 60 + i }));
  const { anchoTubo, columnas } = calcularDisposicion(1920, 1080, ocho);
  expect(columnas[0]!.x).toBeLessThanOrEqual(5);
  expect(columnas[7]!.x + anchoTubo).toBeGreaterThanOrEqual(1915);
  expect(columnas[1]!.x - columnas[0]!.x - anchoTubo).toBeCloseTo(10);
});

test("con muchos o pocos tubos no se deforman ni se salen", () => {
  for (const cantidad of [1, 4, 15]) {
    const tubos = Array.from({ length: cantidad }, (_, i) => ({ ...escena.tubos[0]!, midi: i }));
    const { anchoTubo, altoBloque, columnas } = calcularDisposicion(1920, 1080, tubos);
    expect(columnas[0]!.x).toBeGreaterThanOrEqual(0);
    expect(columnas.at(-1)!.x + anchoTubo).toBeLessThanOrEqual(1920);
    expect(altoBloque / anchoTubo).toBeLessThan(0.55);
    expect(anchoTubo).toBeLessThanOrEqual(320);
  }
});

test("la imagen guarda la proporción en otros tamaños", () => {
  const base = calcularDisposicion(1920, 1080, escena.tubos);
  const doble = calcularDisposicion(3840, 2160, escena.tubos);
  expect(doble.yGolpe).toBeCloseTo(base.yGolpe * 2);
  expect(doble.columnas[2]!.x).toBeCloseTo(base.columnas[2]!.x * 2);
});

test("la línea de compás no se repite como pulso", () => {
  const soloLineas = { golpes: [], tubos: [] };
  // En t = 3 se ven los pulsos de 3, 4 y 5; el de 4 es el compás 2.
  const conPulsos = ordenesEn(3, soloLineas);
  const sinPulsos = ordenesEn(3, { ...soloLineas, pulsos: [] });
  const sinNada = ordenesEn(3, { ...soloLineas, pulsos: [], compases: [] });
  const rectangulos = (ordenes: Orden[]) => ordenes.filter((o) => o.nombre === "fillRect").length;
  expect(rectangulos(sinPulsos) - rectangulos(sinNada)).toBe(1);
  expect(rectangulos(conPulsos) - rectangulos(sinPulsos)).toBe(2);
});

test("la anticipación decide cuándo aparece un bloque", () => {
  // Cada nombre lleva un solo contorno.
  const nombres = (anticipacion: number) =>
    ordenesEn(0.5, {}, anticipacion).filter((o) => o.nombre === "strokeText" && o.args[0] === "Do")
      .length;
  expect(nombres(1)).toBe(1); // Solo el del tubo.
  expect(nombres(2)).toBe(2);
  expect(() => ordenesEn(0, {}, 0)).toThrow(RangeError);
  expect(() => ordenesEn(0, {}, Number.NaN)).toThrow(RangeError);
});

test("el destello solo afecta al tubo golpeado", () => {
  // Nueve chispas por golpe.
  const chispas = (t: number) => ordenesEn(t).filter((o) => o.nombre === "moveTo").length;
  const sinGolpes = (t: number) =>
    ordenesEn(t, { golpes: [] }).filter((o) => o.nombre === "lineTo").length;
  expect(sinGolpes(2)).toBe(0);
  expect(chispas(1.99)).toBe(0);
  // Además de las chispas, el recorte de la boca empieza con un moveTo.
  expect(chispas(2)).toBe(9 + 1);
  expect(chispas(3.1)).toBe(2 * (9 + 1));
  expect(chispas(2.5)).toBe(0);
});

test("Sol lleva anillos y Fa no, en el tubo y en el bloque", () => {
  const anillos = (midi: number) => {
    const { color } = escena.tubos.find((tubo) => tubo.midi === midi)!;
    return ordenesEn(2.5, { golpes: [{ t: 3, midi }] }).filter(
      (o) => o.nombre === "fill" && o.estado.fillStyle === colorDeMarca(color),
    ).length;
  };
  expect(anillos(65)).toBe(2); // Los del tubo de Sol.
  expect(anillos(67)).toBe(4);
});

test("con cualquier color se leen los nombres y se distinguen las marcas y el volumen", () => {
  // El contorno separa la letra blanca del tubo, sea cual sea su color.
  expect(contraste(LETRA, CONTORNO)).toBeGreaterThan(7);
  for (const color of ["#ffffff", "#ffeb00", "#fdd835", "#000000", "#1b7f3b", "#e53935"]) {
    expect(contraste(colorDeMarca(color), plastico(color))).toBeGreaterThan(3);
  }
  expect(claridad(plastico("#000000"))).toBeGreaterThan(0.1);
  expect(plastico("#e53935")).toBe("#e53935");
});

test("el fondo se elige y su título se lee", () => {
  const colores = FONDOS.map((fondo) => {
    const { contexto, ordenes } = crearContexto();
    dibujar(contexto, escena, 1, { anticipacion: 2, fondo });
    const { fondo: tonos, tinta, compas, numero } = TEMAS[fondo];
    for (const tono of tonos) expect(contraste(tinta, tono)).toBeGreaterThan(7);
    expect(contraste(numero, compas)).toBeGreaterThan(4.5);
    return JSON.stringify(ordenes.find((o) => o.nombre === "fillRect"));
  });
  expect(new Set(colores).size).toBe(FONDOS.length);
  const otro = { anticipacion: 2, fondo: "verde" as never };
  expect(() => dibujar(crearContexto().contexto, escena, 1, otro)).toThrow(RangeError);
});

test("un título largo se recorta", () => {
  const titulo = "Canción ".repeat(30);
  const escrito = String(textos(ordenesEn(0, { titulo })).find((x) => String(x).startsWith("Canción")));
  expect(escrito.endsWith("…")).toBe(true);
  expect(escrito.length * 25).toBeLessThanOrEqual(1920);
});

test("una escena vacía se dibuja sin errores", () => {
  const vacia = { duracion: 0, tubos: [], golpes: [], pulsos: [], compases: [] };
  expect(() => ordenesEn(0, vacia)).not.toThrow();
});
