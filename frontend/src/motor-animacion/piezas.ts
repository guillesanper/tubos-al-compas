/** Las partes de la imagen que no dependen de `t`. */

import type { Escena } from "../puente/contratos";
import { conOpacidad, plastico } from "./color";
import { pintarResplandor, radioDelResplandor } from "./destello";
import { calcularDisposicion, type Columna, type Disposicion } from "./disposicion";
import { type ImagenDeFondo, pintarImagen } from "./imagen";
import { ajustarTexto, fuente } from "./letra";
import { type Contexto2D, crearPieza, estaEnMemoria, type Pieza } from "./lienzo";
import { elegirTema, type Fondo, type Tema } from "./temas";
import { pintarBloque, pintarTubo } from "./tubo";

export interface PiezasDeTubo {
  columna: Columna;
  reposo: Pieza;
  encendido: Pieza;
  resplandor: Pieza;
  bloque: Pieza;
}

export interface Piezas {
  tema: Tema;
  disposicion: Disposicion;
  /** Fondo, imagen, carriles, título y barra de progreso vacía. */
  fondo: Pieza;
  tubos: PiezasDeTubo[];
}

let ultimas: { clave: string; piezas: Piezas } | null = null;

/**
 * Las piezas de esta escena y este tamaño. Se guardan las últimas porque hacerlas cuesta más que
 * el resto del fotograma. La clave tiene todo lo que influye en ellas, así que el resultado es el
 * mismo que haciéndolas cada vez.
 */
export function prepararPiezas(
  contexto: Contexto2D,
  escena: Escena,
  fondo: Fondo,
  imagen: ImagenDeFondo | null,
): Piezas {
  const { width, height } = contexto.canvas;
  const enMemoria = estaEnMemoria(contexto);
  const suImagen = imagen && [imagen.id, imagen.velo];
  const clave = JSON.stringify([
    width, height, enMemoria, fondo, suImagen, escena.titulo, escena.tubos,
  ]);
  if (ultimas?.clave === clave) return ultimas.piezas;

  const tema = elegirTema(fondo, imagen !== null);
  const disposicion = calcularDisposicion(width, height, escena.tubos);
  const piezas: Piezas = {
    tema,
    disposicion,
    fondo: crearPieza({ x: 0, y: 0, ancho: width, alto: height }, enMemoria, (lienzo) =>
      pintarFondo(lienzo, escena.titulo, disposicion, tema, imagen),
    ),
    tubos: disposicion.columnas.map((columna) =>
      prepararTubo(columna, disposicion, tema, enMemoria),
    ),
  };
  ultimas = { clave, piezas };
  return piezas;
}

function prepararTubo(
  columna: Columna,
  disposicion: Disposicion,
  tema: Tema,
  enMemoria: boolean,
): PiezasDeTubo {
  const { alto, altoBloque, anchoTubo, escalaTubo, radioBoca, yGolpe } = disposicion;
  const zonaTubo = {
    x: columna.x - 1,
    y: yGolpe - radioBoca - 1,
    ancho: anchoTubo + 2,
    alto: alto - yGolpe + radioBoca + 1,
  };
  const zonaBloque = {
    x: columna.x,
    y: -altoBloque - 1,
    ancho: anchoTubo,
    alto: altoBloque + 9 * escalaTubo + 1,
  };
  const radio = radioDelResplandor(disposicion);
  const zonaResplandor = {
    x: columna.centro - radio,
    y: yGolpe - radio,
    ancho: 2 * radio,
    alto: 2 * radio,
  };
  return {
    columna,
    reposo: crearPieza(zonaTubo, enMemoria, (l) => pintarTubo(l, columna, disposicion, false)),
    encendido: crearPieza(zonaTubo, enMemoria, (l) => pintarTubo(l, columna, disposicion, true)),
    resplandor: crearPieza(zonaResplandor, enMemoria, (l) =>
      pintarResplandor(l, columna, disposicion, tema),
    ),
    bloque: crearPieza(zonaBloque, enMemoria, (l) => pintarBloque(l, columna, disposicion)),
  };
}

function pintarFondo(
  contexto: Contexto2D,
  titulo: string,
  disposicion: Disposicion,
  tema: Tema,
  imagen: ImagenDeFondo | null,
): void {
  const { ancho, alto, escala, margen, columnas } = disposicion;
  const degradado = contexto.createLinearGradient(0, 0, 0, alto);
  degradado.addColorStop(0, tema.fondo[0]);
  degradado.addColorStop(1, tema.fondo[1]);
  contexto.fillStyle = degradado;
  contexto.fillRect(0, 0, ancho, alto);
  // Encima del fondo: es lo que se ve por donde la imagen es transparente.
  if (imagen) pintarImagen(contexto, imagen, ancho, alto, tema);
  for (const columna of columnas) pintarCarril(contexto, columna, disposicion, tema.carril);

  contexto.fillStyle = tema.tinta;
  contexto.font = fuente(600, 46 * escala);
  contexto.textAlign = "left";
  contexto.fillText(ajustarTexto(contexto, titulo, ancho - 2 * margen), margen, 74 * escala);
  contexto.fillStyle = tema.pendiente;
  pintarBarra(contexto, disposicion, 1);
}

/** Franja de color que baja hasta la boca y ayuda a ver a qué tubo va cada bloque. */
export function pintarCarril(
  contexto: Contexto2D,
  { tubo, x }: Columna,
  { anchoTubo, recorrido, yAparicion, yGolpe }: Disposicion,
  opacidad: number,
): void {
  const color = plastico(tubo.color);
  const degradado = contexto.createLinearGradient(0, yAparicion, 0, yGolpe);
  degradado.addColorStop(0, conOpacidad(color, 0));
  degradado.addColorStop(1, conOpacidad(color, opacidad));
  contexto.fillStyle = degradado;
  contexto.fillRect(x, yAparicion, anchoTubo, recorrido);
}

/** Barra de progreso, con el color de relleno que haya puesto. */
export function pintarBarra(
  contexto: Contexto2D,
  { ancho, escala, margen }: Disposicion,
  parte: number,
): void {
  const grosor = 14 * escala;
  const largo = Math.max(grosor, (ancho - 2 * margen) * parte);
  contexto.beginPath();
  contexto.roundRect(margen, 98 * escala, largo, grosor, grosor / 2);
  contexto.fill();
}
