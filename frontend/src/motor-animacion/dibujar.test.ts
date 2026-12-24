import { expect, test } from "vitest";
import type { Escena } from "../puente/contratos";
import { contraste, PAPEL, textoSobre, TINTA } from "./color";
import { type Contexto2D, dibujar } from "./dibujar";
import { calcularDisposicion } from "./disposicion";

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

type Orden = { nombre: string; args: unknown[]; estado: Record<string, unknown> };

/** Contexto que apunta cada orden junto con el estado activo: color, letra, opacidad… */
function crearContexto(width = 1920, height = 1080) {
  const ordenes: Orden[] = [];
  const estado: Record<string, unknown> = { canvas: { width, height } };
  const contexto = new Proxy(estado, {
    get(objeto, nombre: string) {
      if (nombre in objeto) return objeto[nombre];
      return (...args: unknown[]) => {
        if (nombre === "measureText") return { width: String(args[0]).length * 25 };
        if (nombre === "reset") {
          ordenes.length = 0;
          for (const clave of Object.keys(objeto)) if (clave !== "canvas") delete objeto[clave];
        }
        const { canvas: _, ...activo } = objeto;
        ordenes.push({ nombre, args, estado: activo });
      };
    },
  });
  return { contexto: contexto as unknown as Contexto2D, ordenes };
}

function ordenesEn(t: number, cambios: Partial<Escena> = {}, anticipacion = 2): Orden[] {
  const { contexto, ordenes } = crearContexto();
  dibujar(contexto, { ...escena, ...cambios }, t, { anticipacion });
  return ordenes;
}

const textos = (ordenes: Orden[]) =>
  ordenes.filter((o) => o.nombre === "fillText").map((o) => o.args[0]);

test("el mismo instante da el mismo dibujo en cualquier orden", () => {
  const instantes = [-1, 0, 1.5, 2, 2.1, 3, 4.25, 8];
  const { contexto, ordenes } = crearContexto();
  const dibujarEn = (t: number) => {
    dibujar(contexto, escena, t, { anticipacion: 2 });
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

test("en el instante del golpe el bloque descansa sobre su tubo", () => {
  const { yGolpe, altoBloque, columnas } = calcularDisposicion(1920, 1080, escena.tubos);
  const piezas = ordenesEn(2).filter((o) => o.nombre === "roundRect");
  const bloque = piezas.find((o) => o.args[0] === columnas[0]!.x && o.args[3] === altoBloque)!;
  expect(Number(bloque.args[1]) + altoBloque).toBeCloseTo(yGolpe);
});

test("los tubos se alinean por arriba y guardan la proporción", () => {
  const { yGolpe, columnas } = calcularDisposicion(1920, 1080, escena.tubos);
  expect(columnas[3]!.largo / columnas[0]!.largo).toBeCloseTo(0.5);
  expect(yGolpe + columnas[0]!.largo).toBeLessThanOrEqual(1080);
  const enLaLinea = ordenesEn(-10).filter((o) => o.nombre === "roundRect");
  expect(enLaLinea.map((o) => o.args[1])).toEqual(escena.tubos.map(() => yGolpe));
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
  const conPulsos = ordenesEn(3, soloLineas).filter((o) => o.nombre === "fillRect");
  const sinPulsos = ordenesEn(3, { ...soloLineas, pulsos: [] });
  const sinNada = ordenesEn(3, { ...soloLineas, pulsos: [], compases: [] });
  const rectangulos = (ordenes: Orden[]) => ordenes.filter((o) => o.nombre === "fillRect").length;
  expect(rectangulos(sinPulsos) - rectangulos(sinNada)).toBe(1);
  expect(conPulsos.length - rectangulos(sinPulsos)).toBe(2);
});

test("la anticipación decide cuándo aparece un bloque", () => {
  const nombres = (anticipacion: number) =>
    textos(ordenesEn(0.5, {}, anticipacion)).filter((texto) => texto === "Do").length;
  expect(nombres(1)).toBe(1); // Solo el del tubo.
  expect(nombres(2)).toBe(2);
  expect(() => ordenesEn(0, {}, 0)).toThrow(RangeError);
  expect(() => ordenesEn(0, {}, Number.NaN)).toThrow(RangeError);
});

test("el destello solo afecta al tubo golpeado", () => {
  const arcos = (t: number) => ordenesEn(t).filter((o) => o.nombre === "arc");
  expect(arcos(1.99)).toHaveLength(0);
  expect(arcos(2)).toHaveLength(1);
  expect(arcos(3.1)).toHaveLength(2);
  expect(arcos(2.5)).toHaveLength(0);
});

test("Sol lleva franjas y Fa no, en el tubo y en el bloque", () => {
  const franjas = (midi: number) =>
    ordenesEn(2.5, { golpes: [{ t: 3, midi }] }).filter(
      (o) => o.nombre === "fillRect" && o.estado.fillStyle === PAPEL,
    ).length;
  expect(franjas(65)).toBe(2); // Las del tubo de Sol.
  expect(franjas(67)).toBe(4);
});

test("los nombres se leen sobre el color de su tubo", () => {
  const colores = ["#e53935", "#fb8c00", "#fdd835", "#9ccc65", "#1b7f3b", "#7e57c2", "#f06292"];
  for (const color of colores) {
    // Es texto grande: WCAG pide 3.
    expect(contraste(textoSobre(color), color)).toBeGreaterThan(3);
  }
  expect(contraste(PAPEL, TINTA)).toBeGreaterThan(7);
});

test("un título largo se recorta", () => {
  const titulo = "Canción ".repeat(30);
  const escrito = String(textos(ordenesEn(0, { titulo })).at(-1));
  expect(escrito.endsWith("…")).toBe(true);
  expect(escrito.length * 25).toBeLessThanOrEqual(1920);
});

test("una escena vacía se dibuja sin errores", () => {
  const vacia = { duracion: 0, tubos: [], golpes: [], pulsos: [], compases: [] };
  expect(() => ordenesEn(0, vacia)).not.toThrow();
});
