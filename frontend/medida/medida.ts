/**
 * Mide el motor a 1080p y comprueba que cada instante da siempre la misma
 * imagen. Solo se abre con `npm run dev`: no forma parte de la aplicación.
 */

import "@fontsource/lexend/latin-400.css";
import "@fontsource/lexend/latin-600.css";
import { AJUSTES_INICIALES, dibujar, PESOS_LEXEND } from "../src/motor-animacion/dibujar";
import type { Escena } from "../src/puente/contratos";
import datos from "./escena.json";

const FPS = 60;
const CALENTAMIENTO = 60;
const FOTOGRAMAS = 1200;

const escena: Escena = datos;
const lienzo = document.querySelector<HTMLCanvasElement>("#lienzo")!;
const contexto = lienzo.getContext("2d")!;

const pintar = (t: number) => dibujar(contexto, escena, t, AJUSTES_INICIALES);

function resumir(tiempos: number[]) {
  const orden = tiempos.toSorted((a, b) => a - b);
  const percentil = (p: number) => orden[Math.floor((orden.length - 1) * p)]!;
  return { mediana: percentil(0.5), p95: percentil(0.95), maximo: percentil(1) };
}

/** Leer un píxel obliga al navegador a terminar el dibujo pendiente. */
function medir() {
  const llamada: number[] = [];
  const completo: number[] = [];
  for (let n = -CALENTAMIENTO; n < FOTOGRAMAS; n++) {
    const inicio = performance.now();
    pintar(Math.max(0, n) / FPS);
    const llamado = performance.now();
    contexto.getImageData(0, 0, 1, 1);
    const fin = performance.now();
    if (n < 0) continue;
    llamada.push(llamado - inicio);
    completo.push(fin - inicio);
  }
  return { llamada: resumir(llamada), completo: resumir(completo) };
}

async function huella(t: number): Promise<string> {
  pintar(t);
  const { data } = contexto.getImageData(0, 0, lienzo.width, lienzo.height);
  const resumen = await crypto.subtle.digest("SHA-256", data);
  return Array.from(new Uint8Array(resumen), (b) => b.toString(16).padStart(2, "0")).join("");
}

/** Los mismos instantes en orden, al revés y a saltos. */
async function esReproducible(): Promise<boolean> {
  const instantes = Array.from({ length: 24 }, (_, n) => (n * escena.duracion) / 23);
  const referencia = new Map<number, string>();
  for (const t of instantes) referencia.set(t, await huella(t));
  if (new Set(referencia.values()).size !== instantes.length) return false;
  const saltos = instantes.map((_, n) => instantes[(n * 7) % instantes.length]!);
  for (const t of [...instantes.toReversed(), ...saltos]) {
    if ((await huella(t)) !== referencia.get(t)) return false;
  }
  return true;
}

function tarjetaGrafica(): string {
  const gl = document.createElement("canvas").getContext("webgl");
  const extension = gl?.getExtension("WEBGL_debug_renderer_info");
  if (!gl || !extension) return "sin WebGL";
  return String(gl.getParameter(extension.UNMASKED_RENDERER_WEBGL));
}

await Promise.all(PESOS_LEXEND.map((peso) => document.fonts.load(`${peso} 20px Lexend`)));
const medidas = medir();
const informe = {
  tamano: `${lienzo.width} × ${lienzo.height}`,
  fotogramas: FOTOGRAMAS,
  ms: medidas,
  reproducible: await esReproducible(),
  grafica: tarjetaGrafica(),
  navegador: navigator.userAgent,
};
pintar(6.15);
document.querySelector("#informe")!.textContent = JSON.stringify(informe, null, 2);
document.body.dataset.listo = "si";
