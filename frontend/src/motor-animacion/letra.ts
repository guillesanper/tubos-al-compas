/** Textos del dibujo, en Lexend. */

import type { Contexto2D } from "./lienzo";

/** Quien dibuja debe tener cargados estos pesos de Lexend antes de empezar. */
export const PESOS_LEXEND = [600, 800] as const;

/** Letra y contorno de los nombres. El contorno los separa de cualquier color de tubo. */
export const LETRA = "#ffffff";
export const CONTORNO = "#18212a";

export function fuente(peso: (typeof PESOS_LEXEND)[number], cuerpo: number): string {
  return `${peso} ${cuerpo}px Lexend, sans-serif`;
}

/** Nombre grande, blanco, con contorno y sombra. Se encoge si no cabe en `ancho`. */
export function escribirNombre(
  contexto: Contexto2D,
  nombre: string,
  x: number,
  y: number,
  cuerpoMaximo: number,
  ancho: number,
): void {
  contexto.font = fuente(800, cuerpoMaximo);
  const medido = contexto.measureText(nombre).width;
  const cuerpo = cuerpoMaximo * Math.min(1, ancho / Math.max(medido, 1));
  const base = y + cuerpo * 0.35;

  contexto.font = fuente(800, cuerpo);
  contexto.textAlign = "center";
  contexto.lineJoin = "round";
  contexto.lineWidth = cuerpo * 0.11;
  contexto.fillStyle = "rgba(0, 0, 0, 0.45)";
  contexto.fillText(nombre, x + cuerpo * 0.045, base + cuerpo * 0.07);
  contexto.strokeStyle = CONTORNO;
  contexto.strokeText(nombre, x, base);
  contexto.fillStyle = LETRA;
  contexto.fillText(nombre, x, base);
}

/** Recorta con puntos suspensivos el texto que no cabe. */
export function ajustarTexto(contexto: Contexto2D, texto: string, ancho: number): string {
  if (contexto.measureText(texto).width <= ancho) return texto;
  const letras = [...texto];
  while (letras.length > 0 && contexto.measureText(`${letras.join("")}…`).width > ancho) {
    letras.pop();
  }
  return `${letras.join("").trimEnd()}…`;
}
