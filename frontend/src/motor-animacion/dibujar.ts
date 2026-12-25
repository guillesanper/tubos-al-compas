/**
 * Motor de dibujo, común a la vista previa, el aula y el vídeo.
 *
 * No usa React ni el DOM: funciona también en un worker con OffscreenCanvas.
 */

import type { Escena, Golpe } from "../puente/contratos";
import { destelloDelTubo, dibujarChispas, hundimiento, tragado } from "./destello";
import type { Columna, Disposicion } from "./disposicion";
import type { ImagenDeFondo } from "./imagen";
import { fuente } from "./letra";
import type { Contexto2D } from "./lienzo";
import { pintarBarra, pintarCarril, type PiezasDeTubo, prepararPiezas } from "./piezas";
import { type Fondo, FONDOS, type Tema } from "./temas";
import { bordeInferior, esVisible, progreso } from "./tiempo";
import { altoDelHueco } from "./tubo";

/** Lo que elige quien mira y no forma parte de la canción. */
export interface AjustesVista {
  /** Segundos que un bloque tarda en caer. La velocidad se deriva de aquí. */
  anticipacion: number;
  fondo: Fondo;
  /** Va encima del fondo, que sigue decidiendo los colores de lo demás. */
  imagen: ImagenDeFondo | null;
}

export const AJUSTES_INICIALES: Readonly<AjustesVista> = {
  anticipacion: 2,
  fondo: "oscuro",
  imagen: null,
};

/** Lo que se añade a la opacidad del carril en el instante del golpe. */
const CARRIL_ENCENDIDO = 0.22;

/** Un tubo en el instante que se dibuja. */
interface Estado extends PiezasDeTubo {
  destello: number;
  /** Lo que ha bajado el tubo por el golpe. */
  dy: number;
}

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
  const { anticipacion, fondo, imagen } = ajustes;
  if (!(anticipacion > 0 && Number.isFinite(anticipacion))) {
    throw new RangeError("La anticipación debe ser un número de segundos mayor que 0.");
  }
  if (!FONDOS.includes(fondo)) throw new RangeError(`No existe el fondo «${fondo}».`);
  const piezas = prepararPiezas(contexto, escena, fondo, imagen);
  const { disposicion, tema } = piezas;
  const { ancho, alto, escalaTubo, yAparicion, recorrido } = disposicion;
  const tubos = piezas.tubos.map((tubo): Estado => {
    const destello = destelloDelTubo(escena.golpes, tubo.columna.tubo.midi, t);
    return { ...tubo, destello, dy: hundimiento(destello) * escalaTubo };
  });
  const golpeados = tubos.filter(({ destello }) => destello > 0);

  contexto.reset();
  piezas.fondo(contexto);
  for (const { columna, destello } of golpeados) {
    pintarCarril(contexto, columna, disposicion, CARRIL_ENCENDIDO * destello);
  }
  recortar(contexto, 0, yAparicion, ancho, recorrido, () =>
    dibujarLineas(contexto, escena, t, anticipacion, disposicion, tema),
  );
  // El resplandor va detrás de los tubos y de los bloques: no tapa ningún nombre.
  for (const { columna, destello, resplandor } of golpeados) {
    contexto.globalAlpha = destello;
    resplandor(contexto);
    dibujarChispas(contexto, columna, destello, disposicion, tema);
  }
  for (const { destello, dy, encendido, reposo } of tubos) {
    reposo(contexto, dy);
    if (destello === 0) continue;
    contexto.globalAlpha = destello;
    encendido(contexto, dy);
    contexto.globalAlpha = 1;
  }
  recortar(contexto, 0, yAparicion, ancho, alto - yAparicion, () =>
    dibujarGolpes(contexto, escena.golpes, t, anticipacion, disposicion, tubos),
  );
  dibujarProgreso(contexto, progreso(t, escena.duracion), disposicion, tema);
}

function recortar(
  contexto: Contexto2D,
  x: number,
  y: number,
  ancho: number,
  alto: number,
  pintar: () => void,
): void {
  contexto.save();
  contexto.beginPath();
  contexto.rect(x, y, ancho, alto);
  contexto.clip();
  pintar();
  contexto.restore();
}

function dibujarLineas(
  contexto: Contexto2D,
  escena: Escena,
  t: number,
  anticipacion: number,
  { ancho, escala, yGolpe, recorrido }: Disposicion,
  tema: Tema,
): void {
  const altura = (tLinea: number) => bordeInferior(tLinea, t, anticipacion, yGolpe, recorrido);

  contexto.fillStyle = tema.linea;
  for (const pulso of escena.pulsos) {
    // El pulso 1 es la línea de compás, que se dibuja después.
    if (pulso.numero === 1 || !esVisible(pulso.t, t, anticipacion)) continue;
    const grosor = 3 * escala;
    contexto.fillRect(0, altura(pulso.t) - grosor / 2, ancho, grosor);
  }

  contexto.font = fuente(600, 30 * escala);
  contexto.textAlign = "center";
  for (const compas of escena.compases) {
    if (!esVisible(compas.t, t, anticipacion)) continue;
    const grosor = 6 * escala;
    const y = altura(compas.t);
    contexto.fillStyle = tema.compas;
    contexto.fillRect(0, y - grosor / 2, ancho, grosor);
    // El número va debajo de la línea: encima lo taparía el bloque del primer pulso.
    const numero = String(compas.numero);
    const etiqueta = Math.max(58 * escala, contexto.measureText(numero).width + 24 * escala);
    contexto.beginPath();
    contexto.roundRect(0, y, etiqueta, 45 * escala, [0, 0, 14 * escala, 0]);
    contexto.fill();
    contexto.fillStyle = tema.numero;
    contexto.fillText(numero, etiqueta / 2, y + 34 * escala);
  }
}

function dibujarGolpes(
  contexto: Contexto2D,
  golpes: readonly Golpe[],
  t: number,
  anticipacion: number,
  disposicion: Disposicion,
  tubos: readonly Estado[],
): void {
  const { yGolpe, recorrido } = disposicion;
  const porMidi = new Map(tubos.map((tubo) => [tubo.columna.tubo.midi, tubo]));

  // Del último al primero: si dos bloques se pisan, el próximo queda delante.
  for (let i = golpes.length - 1; i >= 0; i--) {
    const golpe = golpes[i]!;
    if (!esVisible(golpe.t, t, anticipacion)) continue;
    const tubo = porMidi.get(golpe.midi);
    if (!tubo) continue;

    const y = bordeInferior(golpe.t, t, anticipacion, yGolpe, recorrido);
    if (t < golpe.t) {
      tubo.bloque(contexto, y);
      continue;
    }
    // Ya está dentro: el borde de delante de la boca lo va tapando.
    contexto.save();
    recortarBoca(contexto, tubo.columna, yGolpe + tubo.dy, disposicion);
    tubo.bloque(contexto, y + tragado(golpe.t, t, anticipacion, disposicion));
    contexto.restore();
  }
}

/** Deja ver lo que hay por encima de la boca y, dentro de ella, hasta el borde de delante. */
function recortarBoca(
  contexto: Contexto2D,
  { centro, x }: Columna,
  y: number,
  { anchoBloque, anchoTubo, radioBoca }: Disposicion,
): void {
  const radio = anchoBloque / 2;
  contexto.beginPath();
  contexto.moveTo(x, 0);
  contexto.lineTo(x + anchoTubo, 0);
  contexto.lineTo(x + anchoTubo, y);
  contexto.lineTo(centro + radio, y);
  contexto.ellipse(centro, y, radio, altoDelHueco(radioBoca), 0, 0, Math.PI);
  contexto.lineTo(x, y);
  contexto.closePath();
  contexto.clip();
}

function dibujarProgreso(
  contexto: Contexto2D,
  avance: number,
  disposicion: Disposicion,
  tema: Tema,
): void {
  const { ancho, escala, margen } = disposicion;
  contexto.fillStyle = tema.tinta;
  pintarBarra(contexto, disposicion, avance);
  contexto.beginPath();
  const x = margen + (ancho - 2 * margen) * avance;
  contexto.arc(x, 105 * escala, 13 * escala, 0, 2 * Math.PI);
  contexto.fill();
}
