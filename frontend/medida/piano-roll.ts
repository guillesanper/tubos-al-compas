/** Mide lo que tarda en dibujarse el piano roll con 1000 notas a la vista. Solo con `npm run dev`. */

import "@fontsource/lexend/latin-600.css";
import { dibujarPianoRoll } from "../src/piano-roll/dibujar";
import { crearOnda } from "../src/ritmo/onda";
import escena from "./escena.json";

const DURACION = 240;
const VECES = 300;
const contexto = document.querySelector<HTMLCanvasElement>("#lienzo")!.getContext("2d")!;
const notas = Array.from({ length: 1000 }, (_, i) => ({
  tick: i * 180,
  duracion: 180,
  // Todas caben en las filas que se ven, y muchas no tienen tubo.
  midi: 58 + ((i * 7) % 18),
}));
const extremos = Int8Array.from({ length: DURACION * 400 }, (_, i) => ((i * 7919) % 200) - 100);
const lamina = {
  notas,
  seleccion: new Set(notas.filter((_, i) => i % 5 === 0)),
  tubos: escena.tubos,
  onda: crearOnda(extremos, 200),
  rejilla: 120,
  celda: null,
  trozo: { inicio: 0, fin: 1920 },
  teclas: new Set<number>(),
  letras: new Map<number, string>(),
  rectangulo: null,
};
const ritmo = { negras_por_minuto: 96, numerador: 4, denominador: 4, compas_1: 0.5, margen: 0.001 };

function medir(ancho: number) {
  const tiempos: number[] = [];
  for (let n = -30; n < VECES; n++) {
    const desde = ((DURACION - ancho) * Math.max(0, n)) / VECES;
    const vista = { desde, ancho };
    const plano = { ancho: 920, alto: 416, vista, arriba: 76, ritmo, semitonos: 0, duracion: DURACION };
    const inicio = performance.now();
    dibujarPianoRoll(contexto, plano, lamina, 2);
    // Obliga al navegador a terminar el dibujo pendiente.
    contexto.getImageData(0, 0, 1, 1);
    if (n >= 0) tiempos.push(performance.now() - inicio);
  }
  const orden = tiempos.sort((a, b) => a - b);
  return { mediana: orden[VECES / 2]!, p95: orden[Math.floor(VECES * 0.95)]! };
}

await document.fonts.load("600 11px Lexend");
const informe = { "toda la canción": medir(DURACION), "10 segundos": medir(10) };
document.querySelector("#informe")!.textContent = JSON.stringify(informe, null, 2);
document.body.dataset.listo = "si";
