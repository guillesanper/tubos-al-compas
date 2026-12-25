/** El tubo y su bloque: cilindros de plástico del color que se elija. */

import type { Tubo } from "../puente/contratos";
import { aclarar, BLANCO, colorDeMarca, conOpacidad, oscurecer, plastico } from "./color";
import type { Columna, Disposicion } from "./disposicion";
import { escribirNombre } from "./letra";
import type { Contexto2D } from "./lienzo";

const VUELTA = 2 * Math.PI;

/** Volumen de un cilindro: sombra a los lados y un brillo a lo largo. */
function degradadoCilindro(contexto: Contexto2D, x: number, ancho: number, color: string) {
  const base = plastico(color);
  const degradado = contexto.createLinearGradient(x, 0, x + ancho, 0);
  const paradas: ReadonlyArray<readonly [number, string]> = [
    [0, oscurecer(base, 0.46)],
    [0.07, oscurecer(base, 0.24)],
    [0.15, aclarar(base, 0.06)],
    [0.2, aclarar(base, 0.5)],
    [0.245, aclarar(base, 0.5)],
    [0.33, aclarar(base, 0.06)],
    [0.5, base],
    [0.74, base],
    [0.93, oscurecer(base, 0.24)],
    [1, oscurecer(base, 0.14)],
  ];
  for (const [parte, tono] of paradas) degradado.addColorStop(parte, tono);
  return degradado;
}

/** Fa y Sol son verdes: Sol lleva dos anillos para distinguirlo sin color. */
function llevaAnillos(tubo: Tubo): boolean {
  return tubo.midi % 12 === 7;
}

/** La mitad de delante de un aro que rodea el cilindro. */
function rellenarAnillo(
  contexto: Contexto2D,
  centro: number,
  y: number,
  radioX: number,
  radioY: number,
  grosor: number,
): void {
  contexto.beginPath();
  contexto.ellipse(centro, y, radioX, radioY, 0, 0, Math.PI);
  contexto.ellipse(centro, y + grosor, radioX, radioY, 0, Math.PI, 0, true);
  contexto.closePath();
  contexto.fill();
}

/** Dibuja el tubo en reposo o, con `encendido`, como está en el instante del golpe. */
export function pintarTubo(
  contexto: Contexto2D,
  { tubo, x, centro }: Columna,
  { alto, anchoTubo, escalaTubo, labio, radioBoca, yGolpe }: Disposicion,
  encendido: boolean,
): void {
  const base = plastico(tubo.color);
  const radio = anchoTubo / 2;

  contexto.save();
  contexto.beginPath();
  contexto.rect(x, yGolpe, anchoTubo, alto - yGolpe);
  contexto.clip();
  contexto.fillStyle = degradadoCilindro(contexto, x, anchoTubo, tubo.color);
  contexto.fillRect(x, yGolpe, anchoTubo, alto - yGolpe);
  if (llevaAnillos(tubo)) {
    contexto.fillStyle = colorDeMarca(tubo.color);
    for (const bajada of [30, 54]) {
      const y = yGolpe + bajada * escalaTubo;
      rellenarAnillo(contexto, centro, y, radio, radioBoca, 13 * escalaTubo);
    }
  }
  // La sombra del labio, y hacia abajo se va oscureciendo.
  contexto.fillStyle = "rgba(0, 0, 0, 0.2)";
  rellenarAnillo(contexto, centro, yGolpe, radio, radioBoca, 9 * escalaTubo);
  const caida = contexto.createLinearGradient(0, yGolpe + 60 * escalaTubo, 0, alto);
  caida.addColorStop(0, "rgba(0, 0, 0, 0)");
  caida.addColorStop(1, "rgba(0, 0, 0, 0.3)");
  contexto.fillStyle = caida;
  contexto.fillRect(x, yGolpe, anchoTubo, alto - yGolpe);
  if (encendido) {
    const luz = contexto.createLinearGradient(0, yGolpe, 0, yGolpe + 260 * escalaTubo);
    luz.addColorStop(0, conOpacidad(BLANCO, 0.65));
    luz.addColorStop(1, conOpacidad(BLANCO, 0));
    contexto.fillStyle = luz;
    contexto.fillRect(x, yGolpe, anchoTubo, alto - yGolpe);
  }
  contexto.restore();

  pintarBoca(contexto, centro, yGolpe, radio, radioBoca, labio, base, encendido);
  escribirNombre(
    contexto,
    tubo.nombre,
    centro,
    yGolpe + 156 * escalaTubo,
    102 * escalaTubo,
    anchoTubo - 36 * escalaTubo,
  );
}

/** El labio y, dentro, la pared del fondo, que se pierde en la oscuridad. */
function pintarBoca(
  contexto: Contexto2D,
  centro: number,
  y: number,
  radioX: number,
  radioY: number,
  labio: number,
  base: string,
  encendido: boolean,
): void {
  const borde = contexto.createLinearGradient(centro - radioX, 0, centro + radioX, 0);
  borde.addColorStop(0, aclarar(base, 0.02));
  borde.addColorStop(0.3, aclarar(base, 0.5));
  borde.addColorStop(1, aclarar(base, 0.12));
  contexto.fillStyle = borde;
  contexto.beginPath();
  contexto.ellipse(centro, y, radioX, radioY, 0, 0, VUELTA);
  contexto.fill();

  const hueco = altoDelHueco(radioY);
  const interior = contexto.createLinearGradient(0, y - hueco, 0, y + hueco);
  interior.addColorStop(0, oscurecer(base, 0.42));
  interior.addColorStop(0.55, oscurecer(base, 0.74));
  interior.addColorStop(1, oscurecer(base, 0.93));
  contexto.beginPath();
  contexto.ellipse(centro, y, radioX - labio, hueco, 0, 0, VUELTA);
  contexto.fillStyle = interior;
  contexto.fill();
  if (!encendido) return;

  contexto.fillStyle = conOpacidad(aclarar(base, 0.6), 0.75);
  contexto.fill();
  contexto.lineWidth = labio * 0.64;
  contexto.strokeStyle = BLANCO;
  contexto.beginPath();
  contexto.ellipse(centro, y, radioX - labio * 0.36, radioY * 0.91, 0, 0, Math.PI);
  contexto.stroke();
}

/** Mitad del alto del hueco: el labio se ve más fino por delante que por los lados. */
export function altoDelHueco(radioBoca: number): number {
  return radioBoca * 0.8;
}

/** Bloque con el borde inferior en `y = 0`: después se coloca a su altura. */
export function pintarBloque(
  contexto: Contexto2D,
  { tubo, centro }: Columna,
  { anchoBloque: ancho, altoBloque: alto, escalaTubo }: Disposicion,
): void {
  const x = centro - ancho / 2;
  const radio = alto / 2;
  const capsula = (desvioX: number, desvioY: number, recorte: number) => {
    contexto.beginPath();
    contexto.roundRect(
      x + desvioX + recorte,
      -alto + desvioY + recorte,
      ancho - 2 * recorte,
      alto - 2 * recorte,
      radio - recorte,
    );
  };

  capsula(3 * escalaTubo, 7 * escalaTubo, 0);
  contexto.fillStyle = "rgba(0, 0, 0, 0.2)";
  contexto.fill();

  contexto.save();
  capsula(0, 0, 0);
  contexto.fillStyle = degradadoCilindro(contexto, x, ancho, tubo.color);
  contexto.fill();
  contexto.clip();
  const volumen = contexto.createLinearGradient(0, -alto, 0, 0);
  volumen.addColorStop(0, "rgba(255, 255, 255, 0.3)");
  volumen.addColorStop(0.28, "rgba(255, 255, 255, 0)");
  volumen.addColorStop(0.68, "rgba(0, 0, 0, 0)");
  volumen.addColorStop(1, "rgba(0, 0, 0, 0.26)");
  contexto.fillStyle = volumen;
  contexto.fillRect(x, -alto, ancho, alto);
  if (llevaAnillos(tubo)) {
    contexto.fillStyle = colorDeMarca(tubo.color);
    const curva = 9 * escalaTubo;
    for (const y of [-alto + 5 * escalaTubo, -24 * escalaTubo]) {
      rellenarAnillo(contexto, centro, y, ancho / 2, curva, curva);
    }
  }
  contexto.restore();

  // Un canto de su propio color separa dos bloques seguidos sin necesidad de borde negro.
  const canto = 3 * escalaTubo;
  capsula(0, 0, canto / 2);
  contexto.lineWidth = canto;
  contexto.strokeStyle = conOpacidad(aclarar(plastico(tubo.color), 0.35), 0.75);
  contexto.stroke();
  escribirNombre(contexto, tubo.nombre, centro, -alto / 2, alto * 0.54, ancho * 0.8);
}
