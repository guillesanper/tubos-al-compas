/**
 * Motor de dibujo, común a la vista previa, el aula y el vídeo.
 *
 * No usa React ni el DOM: funciona también en un worker con OffscreenCanvas.
 */

import type { Escena, Golpe, Tubo } from "../puente/contratos";
import { FONDO, LINEA, PAPEL, textoSobre, TINTA, TINTA_SUAVE } from "./color";
import { calcularDisposicion, type Columna, type Disposicion } from "./disposicion";
import { bordeInferior, esVisible, intensidadDestello, progreso } from "./tiempo";

export type Contexto2D = CanvasRenderingContext2D | OffscreenCanvasRenderingContext2D;

/** Lo que elige quien mira y no forma parte de la canción. */
export interface AjustesVista {
  /** Segundos que un bloque tarda en caer. La velocidad se deriva de aquí. */
  anticipacion: number;
}

export const AJUSTES_INICIALES: Readonly<AjustesVista> = { anticipacion: 2 };

/** Quien dibuja debe tener cargados estos pesos de Lexend antes de empezar. */
export const PESOS_LEXEND = [400, 600] as const;

/**
 * Dibuja el instante `t`, en segundos, y ocupa todo el lienzo de `contexto`.
 *
 * Es una función pura: la imagen depende solo de los argumentos y del tamaño
 * del lienzo. El estado previo del contexto se descarta. `t` puede ser negativo,
 * para que los primeros bloques caigan antes de que empiece la canción.
 */
export function dibujar(
  contexto: Contexto2D,
  escena: Escena,
  t: number,
  ajustes: Readonly<AjustesVista>,
): void {
  const { anticipacion } = ajustes;
  if (!(anticipacion > 0 && Number.isFinite(anticipacion))) {
    throw new RangeError("La anticipación debe ser un número de segundos mayor que 0.");
  }
  const { width, height } = contexto.canvas;
  const disposicion = calcularDisposicion(width, height, escena.tubos);

  contexto.reset();
  contexto.fillStyle = FONDO;
  contexto.fillRect(0, 0, width, height);

  // Lo que cae solo se ve entre la aparición y la línea de golpe.
  contexto.save();
  contexto.beginPath();
  contexto.rect(0, disposicion.yAparicion, width, disposicion.recorrido);
  contexto.clip();
  dibujarLineas(contexto, escena, t, anticipacion, disposicion);
  dibujarGolpes(contexto, escena.golpes, t, anticipacion, disposicion);
  contexto.restore();

  for (const columna of disposicion.columnas) {
    dibujarTubo(contexto, columna, destelloDelTubo(escena.golpes, columna.tubo, t), disposicion);
  }
  dibujarLineaDeGolpe(contexto, disposicion);
  dibujarCabecera(contexto, escena.titulo, progreso(t, escena.duracion), disposicion);
}

function dibujarLineas(
  contexto: Contexto2D,
  escena: Escena,
  t: number,
  anticipacion: number,
  { ancho, escala, margen, yGolpe, recorrido }: Disposicion,
): void {
  const altura = (tLinea: number) => bordeInferior(tLinea, t, anticipacion, yGolpe, recorrido);

  contexto.fillStyle = LINEA;
  for (const pulso of escena.pulsos) {
    // El pulso 1 es la línea de compás, que se dibuja después.
    if (pulso.numero === 1 || !esVisible(pulso.t, t, anticipacion)) continue;
    const grosor = 2 * escala;
    contexto.fillRect(margen, altura(pulso.t) - grosor / 2, ancho - 2 * margen, grosor);
  }

  contexto.fillStyle = TINTA_SUAVE;
  contexto.font = fuente(400, 28 * escala);
  contexto.textAlign = "left";
  for (const compas of escena.compases) {
    if (!esVisible(compas.t, t, anticipacion)) continue;
    const grosor = 5 * escala;
    const y = altura(compas.t);
    contexto.fillRect(margen, y - grosor / 2, ancho - 2 * margen, grosor);
    contexto.fillText(String(compas.numero), margen, y - 12 * escala);
  }
}

function dibujarGolpes(
  contexto: Contexto2D,
  golpes: readonly Golpe[],
  t: number,
  anticipacion: number,
  disposicion: Disposicion,
): void {
  const { anchoTubo, altoBloque, escala, yGolpe, recorrido } = disposicion;
  const porMidi = new Map(disposicion.columnas.map((columna) => [columna.tubo.midi, columna]));

  // Del último al primero: si dos bloques se pisan, el próximo queda delante.
  for (let i = golpes.length - 1; i >= 0; i--) {
    const golpe = golpes[i]!;
    if (!esVisible(golpe.t, t, anticipacion)) continue;
    const columna = porMidi.get(golpe.midi);
    if (!columna) continue;

    const { tubo, x } = columna;
    const y = bordeInferior(golpe.t, t, anticipacion, yGolpe, recorrido) - altoBloque;
    // Al llegar al tubo, el bloque se hunde en él mientras dura el destello.
    contexto.globalAlpha = t < golpe.t ? 1 : intensidadDestello(golpe.t, t);
    dibujarPieza(contexto, tubo, x, y, anchoTubo, altoBloque, 14 * escala, escala);
    escribirNombre(contexto, tubo, x + anchoTubo / 2, y + altoBloque / 2, 44 * escala);
  }
  contexto.globalAlpha = 1;
}

/** Con golpes seguidos en el mismo tubo manda el más reciente. */
function destelloDelTubo(golpes: readonly Golpe[], tubo: Tubo, t: number): number {
  let intensidad = 0;
  for (const golpe of golpes) {
    if (golpe.midi === tubo.midi) {
      intensidad = Math.max(intensidad, intensidadDestello(golpe.t, t));
    }
  }
  return intensidad;
}

function dibujarTubo(
  contexto: Contexto2D,
  { tubo, x, largo }: Columna,
  destello: number,
  { anchoTubo, escala, yGolpe }: Disposicion,
): void {
  const centro = x + anchoTubo / 2;
  const radios = [0, 0, 16 * escala, 16 * escala];

  if (destello > 0) {
    // Media onda que se abre sobre la línea de golpe.
    const radio = anchoTubo * (0.95 - 0.35 * destello);
    contexto.globalAlpha = 0.55 * destello;
    contexto.fillStyle = tubo.color;
    contexto.beginPath();
    contexto.arc(centro, yGolpe, radio, Math.PI, 2 * Math.PI);
    contexto.fill();
    contexto.globalAlpha = 1;
  }

  dibujarPieza(contexto, tubo, x, yGolpe, anchoTubo, largo, radios, escala);
  if (destello > 0) {
    contexto.globalAlpha = 0.65 * destello;
    contexto.fillStyle = PAPEL;
    contexto.beginPath();
    contexto.roundRect(x, yGolpe, anchoTubo, largo, radios);
    contexto.fill();
    contexto.globalAlpha = 1;
  }
  escribirNombre(contexto, tubo, centro, yGolpe + 72 * escala, 52 * escala, destello);
}

/** Cuerpo de un tubo o de un bloque: relleno, marca y contorno. */
function dibujarPieza(
  contexto: Contexto2D,
  tubo: Tubo,
  x: number,
  y: number,
  ancho: number,
  alto: number,
  radios: number | number[],
  escala: number,
): void {
  contexto.beginPath();
  contexto.roundRect(x, y, ancho, alto, radios);
  contexto.fillStyle = tubo.color;
  contexto.fill();
  if (llevaFranjas(tubo)) {
    const franja = 10 * escala;
    const separacion = 12 * escala;
    contexto.fillStyle = PAPEL;
    contexto.fillRect(x + separacion, y, franja, alto);
    contexto.fillRect(x + ancho - separacion - franja, y, franja, alto);
  }
  contexto.strokeStyle = TINTA;
  contexto.lineWidth = 4 * escala;
  contexto.stroke();
}

/** Fa y Sol son verdes: Sol lleva dos franjas para distinguirlo sin color. */
function llevaFranjas(tubo: Tubo): boolean {
  return tubo.midi % 12 === 7;
}

function escribirNombre(
  contexto: Contexto2D,
  tubo: Tubo,
  x: number,
  y: number,
  cuerpo: number,
  destello = 0,
): void {
  contexto.font = fuente(600, cuerpo);
  contexto.textAlign = "center";
  // Con el tubo aclarado por el destello, el texto blanco no se leería.
  contexto.fillStyle = destello > 0.3 ? TINTA : textoSobre(tubo.color);
  contexto.fillText(tubo.nombre, x, y + cuerpo * 0.35);
}

function dibujarLineaDeGolpe(
  contexto: Contexto2D,
  { ancho, escala, margen, yGolpe }: Disposicion,
): void {
  const grosor = 10 * escala;
  contexto.fillStyle = TINTA;
  contexto.fillRect(margen, yGolpe - grosor / 2, ancho - 2 * margen, grosor);
}

function dibujarCabecera(
  contexto: Contexto2D,
  titulo: string,
  avance: number,
  { ancho, escala, margen }: Disposicion,
): void {
  const largo = ancho - 2 * margen;
  contexto.fillStyle = TINTA;
  contexto.font = fuente(600, 44 * escala);
  contexto.textAlign = "left";
  contexto.fillText(ajustarTexto(contexto, titulo, largo), margen, 72 * escala);

  const y = 100 * escala;
  const grosor = 12 * escala;
  contexto.fillStyle = LINEA;
  contexto.fillRect(margen, y, largo, grosor);
  contexto.fillStyle = TINTA;
  contexto.fillRect(margen, y, largo * avance, grosor);
}

/** Recorta con puntos suspensivos el texto que no cabe. */
function ajustarTexto(contexto: Contexto2D, texto: string, ancho: number): string {
  if (contexto.measureText(texto).width <= ancho) return texto;
  const letras = [...texto];
  while (letras.length > 0 && contexto.measureText(`${letras.join("")}…`).width > ancho) {
    letras.pop();
  }
  return `${letras.join("").trimEnd()}…`;
}

function fuente(peso: (typeof PESOS_LEXEND)[number], cuerpo: number): string {
  return `${peso} ${cuerpo}px Lexend, sans-serif`;
}
