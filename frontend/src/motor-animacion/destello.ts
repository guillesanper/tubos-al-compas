/** Lo que pasa al golpear un tubo. Todo depende solo de la intensidad, que sale de `t`. */

import type { Golpe } from "../puente/contratos";
import { aclarar, conOpacidad, oscurecer, plastico } from "./color";
import type { Columna, Disposicion } from "./disposicion";
import type { Contexto2D } from "./lienzo";
import type { Tema } from "./temas";
import { DURACION_DESTELLO, intensidadDestello } from "./tiempo";

const CHISPAS = 9;

/** Intensidad del destello de un tubo. Con golpes seguidos manda el más reciente. */
export function destelloDelTubo(golpes: readonly Golpe[], midi: number, t: number): number {
  let intensidad = 0;
  for (const golpe of golpes) {
    if (golpe.midi === midi) intensidad = Math.max(intensidad, intensidadDestello(golpe.t, t));
  }
  return intensidad;
}

/** Cuánto baja el tubo, en píxeles de 1080p: cede de golpe y vuelve despacio a su sitio. */
export function hundimiento(intensidad: number): number {
  if (intensidad <= 0) return 0;
  const pasado = 1 - intensidad;
  return 16 * Math.sin(Math.PI * Math.sqrt(pasado)) * (1 - 0.4 * pasado);
}

/**
 * Lo que un bloque baja de más después del golpe, para que el tubo se lo haya tragado entero
 * cuando se apaga el destello. Hasta el golpe es 0 y arranca sin tirón.
 */
export function tragado(
  tGolpe: number,
  t: number,
  anticipacion: number,
  { altoBloque, radioBoca, recorrido }: Disposicion,
): number {
  if (t <= tGolpe) return 0;
  const parte = (t - tGolpe) / DURACION_DESTELLO;
  const cae = (recorrido / anticipacion) * DURACION_DESTELLO;
  return Math.max(0, altoBloque + 1.25 * radioBoca - cae) * parte * parte;
}

export function radioDelResplandor({ anchoTubo }: Disposicion): number {
  return anchoTubo * 0.95;
}

/** Resplandor en el instante del golpe. Luego solo se hace más transparente. */
export function pintarResplandor(
  contexto: Contexto2D,
  { tubo, centro }: Columna,
  disposicion: Disposicion,
  tema: Tema,
): void {
  const { anchoTubo, yGolpe } = disposicion;
  const radio = radioDelResplandor(disposicion);
  const color = aclarar(plastico(tubo.color), tema.brilloDestello);
  const luz = contexto.createRadialGradient(centro, yGolpe, anchoTubo * 0.2, centro, yGolpe, radio);
  luz.addColorStop(0, conOpacidad(color, 0.85));
  luz.addColorStop(0.5, conOpacidad(color, 0.35));
  luz.addColorStop(1, conOpacidad(color, 0));
  contexto.fillStyle = luz;
  contexto.fillRect(centro - radio, yGolpe - radio, 2 * radio, 2 * radio);
}

/** Rayos en abanico que se alejan de la boca. Son siempre los mismos. */
export function dibujarChispas(
  contexto: Contexto2D,
  { tubo, centro }: Columna,
  intensidad: number,
  { anchoTubo, escalaTubo, yGolpe }: Disposicion,
  tema: Tema,
): void {
  const base = plastico(tubo.color);
  const largas = aclarar(base, tema.brilloDestello);
  const cortas = tema.chispa ?? oscurecer(base, 0.12);
  contexto.globalAlpha = intensidad;
  contexto.lineCap = "round";
  contexto.lineWidth = (9 * intensidad + 2) * escalaTubo;
  for (let i = 0; i < CHISPAS; i++) {
    const corta = i % 2 === 1;
    const angulo = Math.PI * (1.08 + (0.84 * i) / (CHISPAS - 1));
    const desde = anchoTubo * (0.96 - 0.4 * intensidad);
    const hasta = desde + anchoTubo * (corta ? 0.13 : 0.22) * (0.4 + 0.6 * intensidad);
    contexto.strokeStyle = corta ? cortas : largas;
    contexto.beginPath();
    contexto.moveTo(centro + Math.cos(angulo) * desde, yGolpe + Math.sin(angulo) * desde);
    contexto.lineTo(centro + Math.cos(angulo) * hasta, yGolpe + Math.sin(angulo) * hasta);
    contexto.stroke();
  }
  contexto.globalAlpha = 1;
}
