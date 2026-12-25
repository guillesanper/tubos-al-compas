/** Dibujo del piano roll. Sin React y sin estado, como el motor del vídeo, pero aparte de él. */

import { aclarar, claridad, conOpacidad, oscurecer } from "../motor-animacion/color";
import type { Tubo } from "../puente/contratos";
import { aSegundos, aTicks, ticksPorCompas, ticksPorPulso } from "../ritmo/cuentas";
import { type DatosOnda, extremosPorColumna } from "../ritmo/onda";
import type { Edicion } from "./edicion";
import {
  ALTO_FILA,
  ALTO_REGLA,
  ANCHO_TECLADO,
  enX,
  enY,
  filasVisibles,
  marcoDeNota,
  MIDI_MINIMO,
  type Plano,
  type Punto,
  type Trozo,
} from "./geometria";
import { esNegra, nombrar } from "./nombres";

export interface Celda {
  tick: number;
  /** Tal como suena. */
  midi: number;
}

export interface Lamina extends Edicion {
  tubos: readonly Tubo[];
  onda: DatosOnda;
  /** Ticks entre las líneas a las que se ajustan las notas. */
  rejilla: number;
  /** Nula si no se está usando el teclado. */
  celda: Celda | null;
  /** Lo que se repite al reproducir. */
  trozo: Trozo | null;
  /** Las teclas que se están tocando, tal como suenan. */
  teclas: ReadonlySet<number>;
  /** Con qué letra del ordenador se toca cada nota. */
  letras: ReadonlyMap<number, string>;
  /** Esquinas del rectángulo con el que se está eligiendo. */
  rectangulo: readonly [Punto, Punto] | null;
}

const TINTA = "#17303a";
const PAPEL = "#ffffff";
const FILA_NEGRA = "#eef2f3";
const LINEA_FINA = "#e3eaec";
const LINEA_PULSO = "#c3d0d4";
const LINEA_COMPAS = "#5d747d";
const COMPAS_1 = "#a3242f";
const SIN_TUBO = "#9aa7ac";
const ONDA = "#b4c4ca";
const ELEGIDA = "#0b7285";
/** Píxeles que tiene que haber entre dos líneas o dos números para dibujarlos. */
const ENTRE_LINEAS = 8;
const ENTRE_NUMEROS = 34;
/** Una nota más estrecha no lleva borde: no se vería, y con muchas tarda en dibujarse. */
const ANCHO_CON_BORDE = 7;

export function dibujarPianoRoll(
  contexto: CanvasRenderingContext2D,
  plano: Plano,
  lamina: Lamina,
  escala: number,
): void {
  contexto.setTransform(escala, 0, 0, escala, 0, 0);
  contexto.textBaseline = "middle";
  const porMidi = new Map(lamina.tubos.map((tubo) => [tubo.midi, tubo]));
  pintarFilas(contexto, plano, porMidi);
  pintarRegla(contexto, plano, lamina.onda);
  pintarLineas(contexto, plano, lamina.rejilla);
  if (lamina.trozo) pintarTrozo(contexto, plano, lamina.trozo);
  contexto.save();
  contexto.beginPath();
  contexto.rect(ANCHO_TECLADO, ALTO_REGLA, plano.ancho - ANCHO_TECLADO, plano.alto - ALTO_REGLA);
  contexto.clip();
  pintarNotas(contexto, plano, lamina, porMidi);
  pintarSeleccion(contexto, plano, lamina);
  contexto.restore();
  pintarTeclado(contexto, plano, porMidi, lamina);
}

type PorMidi = ReadonlyMap<number, Tubo>;

function* filas({ arriba, alto }: Plano) {
  const ultima = Math.max(MIDI_MINIMO, arriba - filasVisibles(alto));
  for (let midi = arriba; midi >= ultima; midi--) yield midi;
}

function pintarFilas(contexto: CanvasRenderingContext2D, plano: Plano, tubos: PorMidi) {
  contexto.fillStyle = PAPEL;
  contexto.fillRect(0, 0, plano.ancho, plano.alto);
  for (const midi of filas(plano)) {
    const tubo = tubos.get(midi);
    contexto.fillStyle = tubo ? conOpacidad(tubo.color, 0.16) : esNegra(midi) ? FILA_NEGRA : PAPEL;
    contexto.fillRect(ANCHO_TECLADO, enY(plano, midi), plano.ancho, ALTO_FILA);
    contexto.fillStyle = LINEA_FINA;
    contexto.fillRect(ANCHO_TECLADO, enY(plano, midi) + ALTO_FILA - 1, plano.ancho, 1);
  }
}

function pintarRegla(contexto: CanvasRenderingContext2D, plano: Plano, onda: DatosOnda) {
  contexto.fillStyle = PAPEL;
  contexto.fillRect(0, 0, plano.ancho, ALTO_REGLA);
  const columnas = Math.max(1, Math.round(plano.ancho - ANCHO_TECLADO));
  const extremos = extremosPorColumna(onda, plano.vista, columnas);
  const alto = 10 / onda.pico;
  contexto.fillStyle = ONDA;
  for (let i = 0; i < columnas; i++) {
    const y = 28 - extremos[2 * i + 1]! * alto;
    contexto.fillRect(ANCHO_TECLADO + i, y, 1, Math.max(1, 28 - extremos[2 * i]! * alto - y));
  }
}

function pintarLineas(contexto: CanvasRenderingContext2D, plano: Plano, rejilla: number) {
  const { ritmo, vista, alto } = plano;
  const compas = ticksPorCompas(ritmo);
  const enPixeles = (ticks: number) =>
    enX(plano, aSegundos(ritmo, ticks)) - enX(plano, aSegundos(ritmo, 0));
  const desde = aTicks(ritmo, vista.desde);
  const hasta = aTicks(ritmo, vista.desde + vista.ancho);
  const rayar = (paso: number, color: string, y: number) => {
    if (enPixeles(paso) < ENTRE_LINEAS) return;
    contexto.fillStyle = color;
    for (let tick = Math.ceil(desde / paso) * paso; tick <= hasta; tick += paso) {
      contexto.fillRect(Math.round(enX(plano, aSegundos(ritmo, tick))), y, 1, alto - y);
    }
  };
  rayar(rejilla, LINEA_FINA, ALTO_REGLA);
  rayar(ticksPorPulso(ritmo), LINEA_PULSO, ALTO_REGLA);
  rayar(compas, LINEA_COMPAS, 0);

  // Un número de cada 1, 2, 4, 8…, los que quepan. Los compases anteriores al 1 no llevan.
  const salto = 2 ** Math.max(0, Math.ceil(Math.log2(ENTRE_NUMEROS / enPixeles(compas))));
  contexto.font = "600 12px Lexend, sans-serif";
  for (let i = Math.max(0, Math.ceil(desde / compas / salto) * salto); i * compas <= hasta; i += salto) {
    const x = enX(plano, aSegundos(ritmo, i * compas));
    contexto.fillStyle = i === 0 ? COMPAS_1 : TINTA;
    if (i === 0) contexto.fillRect(Math.round(x) - 1, 0, 2, alto);
    contexto.fillText(String(i + 1), x + 5, 10);
  }
}

/** Se apaga lo que queda fuera, y en la regla hay una banda con sus dos extremos. */
function pintarTrozo(contexto: CanvasRenderingContext2D, plano: Plano, { inicio, fin }: Trozo) {
  const [desde, hasta] = [inicio, fin].map((tick) =>
    Math.max(ANCHO_TECLADO, Math.min(plano.ancho, enX(plano, aSegundos(plano.ritmo, tick)))),
  ) as [number, number];
  contexto.fillStyle = conOpacidad(TINTA, 0.14);
  contexto.fillRect(ANCHO_TECLADO, ALTO_REGLA, desde - ANCHO_TECLADO, plano.alto);
  contexto.fillRect(hasta, ALTO_REGLA, plano.ancho - hasta, plano.alto);
  contexto.fillStyle = conOpacidad(ELEGIDA, 0.18);
  contexto.fillRect(desde, 0, hasta - desde, ALTO_REGLA);
  contexto.fillStyle = ELEGIDA;
  contexto.fillRect(desde, ALTO_REGLA - 5, hasta - desde, 4);
}

function pintarNotas(
  contexto: CanvasRenderingContext2D,
  plano: Plano,
  { notas, seleccion }: Lamina,
  tubos: PorMidi,
) {
  contexto.font = "600 11px Lexend, sans-serif";
  for (const nota of notas) {
    const { x, y, ancho } = marcoDeNota(plano, nota);
    if (x > plano.ancho || x + ancho < ANCHO_TECLADO || y < 0 || y > plano.alto) continue;
    const midi = nota.midi + plano.semitonos;
    const tubo = tubos.get(midi);
    const color = tubo?.color ?? SIN_TUBO;
    const elegida = seleccion.has(nota);
    if (ancho < ANCHO_CON_BORDE) {
      contexto.fillStyle = elegida ? TINTA : color;
      contexto.fillRect(x, y + 1.5, ancho, ALTO_FILA - 4);
      continue;
    }
    contexto.beginPath();
    contexto.roundRect(x + 0.5, y + 1.5, ancho - 1, ALTO_FILA - 4, 4);
    contexto.fillStyle = tubo ? color : aclarar(color, 0.55);
    contexto.fill();
    contexto.lineWidth = elegida ? 3 : 1.5;
    contexto.strokeStyle = elegida ? TINTA : oscurecer(color, 0.35);
    // Sin tubo se distingue también sin color: borde a trazos y una equis.
    contexto.setLineDash(tubo || elegida ? [] : [4, 3]);
    contexto.stroke();
    contexto.setLineDash([]);
    if (ancho < 26) continue;
    contexto.fillStyle = tubo && claridad(color) < 0.55 ? PAPEL : TINTA;
    const nombre = tubo ? tubo.nombre : `✕ ${nombrar(midi)}`;
    if (contexto.measureText(nombre).width < ancho - 8) {
      contexto.fillText(nombre, x + 5, y + ALTO_FILA / 2);
    }
  }
}

function pintarSeleccion(
  contexto: CanvasRenderingContext2D,
  plano: Plano,
  { celda, rejilla, rectangulo }: Lamina,
) {
  contexto.strokeStyle = ELEGIDA;
  contexto.lineWidth = 2;
  if (celda) {
    const nota = { tick: celda.tick, duracion: rejilla, midi: celda.midi - plano.semitonos };
    const { x, y, ancho } = marcoDeNota(plano, nota);
    contexto.strokeRect(x, y, Math.max(ancho, 8), ALTO_FILA - 1);
  }
  if (rectangulo) {
    const [[xa, ya], [xb, yb]] = rectangulo;
    contexto.fillStyle = conOpacidad(ELEGIDA, 0.12);
    contexto.fillRect(xa, ya, xb - xa, yb - ya);
    contexto.strokeRect(xa, ya, xb - xa, yb - ya);
  }
}

function pintarTeclado(
  contexto: CanvasRenderingContext2D,
  plano: Plano,
  tubos: PorMidi,
  { teclas, letras }: Lamina,
) {
  contexto.fillStyle = PAPEL;
  contexto.fillRect(0, 0, ANCHO_TECLADO, plano.alto);
  contexto.font = "600 11px Lexend, sans-serif";
  for (const midi of filas(plano)) {
    const y = enY(plano, midi);
    const tubo = tubos.get(midi);
    contexto.fillStyle = esNegra(midi) ? TINTA : PAPEL;
    contexto.fillRect(0, y, esNegra(midi) ? ANCHO_TECLADO * 0.65 : ANCHO_TECLADO, ALTO_FILA - 1);
    if (tubo) {
      contexto.fillStyle = tubo.color;
      contexto.fillRect(ANCHO_TECLADO - 8, y, 8, ALTO_FILA - 1);
    }
    if (teclas.has(midi)) {
      contexto.fillStyle = conOpacidad(ELEGIDA, 0.45);
      contexto.fillRect(0, y, ANCHO_TECLADO, ALTO_FILA - 1);
    }
    contexto.fillStyle = LINEA_PULSO;
    contexto.fillRect(0, y + ALTO_FILA - 1, ANCHO_TECLADO, 1);
    const letra = letras.get(midi);
    if (letra) {
      contexto.textAlign = "right";
      contexto.fillStyle = esNegra(midi) ? ONDA : LINEA_COMPAS;
      contexto.fillText(letra, esNegra(midi) ? ANCHO_TECLADO * 0.65 - 4 : ANCHO_TECLADO - 12, y + ALTO_FILA / 2);
      contexto.textAlign = "left";
    }
    if (!tubo && midi % 12 !== 0) continue;
    contexto.fillStyle = esNegra(midi) ? PAPEL : TINTA;
    contexto.fillText(tubo?.nombre ?? nombrar(midi), 5, y + ALTO_FILA / 2);
  }
  contexto.fillStyle = LINEA_COMPAS;
  contexto.fillRect(ANCHO_TECLADO - 1, 0, 1, plano.alto);
  contexto.fillRect(0, ALTO_REGLA - 1, plano.ancho, 1);
}
