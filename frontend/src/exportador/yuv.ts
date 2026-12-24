/** Conversión a YUV 4:2:0, que ocupa menos de la mitad que RGBA y es lo que comprime x264. */

/** Bytes de un fotograma: un byte de luz por píxel y dos de color por cada cuatro. */
export function bytesPorFotograma(ancho: number, alto: number): number {
  return (ancho * alto * 3) / 2;
}

/**
 * Convierte con bt709 y el rango completo, como Chromium al codificar con WebCodecs.
 * El resultado son los planos Y, U y V, uno detrás de otro. El tamaño debe ser par.
 *
 * Los coeficientes están multiplicados por 65536: con enteros es bastante más rápido.
 * Los de cada fila suman 65536 en Y y 0 en U y V, así que un gris sale sin color.
 */
export function aYuv420(
  rgba: Uint8ClampedArray,
  ancho: number,
  alto: number,
): Uint8Array<ArrayBuffer> {
  const yuv = new Uint8Array(bytesPorFotograma(ancho, alto));
  // Un píxel en cada lectura: en memoria, R es el byte más bajo.
  const pixeles = new Uint32Array(rgba.buffer, rgba.byteOffset, ancho * alto);
  let u = ancho * alto;
  let v = u + u / 4;
  // Casi todo el dibujo es de color liso: se recuerda la última conversión.
  let liso = -1;
  let y = 0;
  let cb = 0;
  let cr = 0;
  for (let fila = 0; fila < alto; fila += 2) {
    let arriba = fila * ancho;
    let abajo = arriba + ancho;
    for (const fin = abajo; arriba < fin; arriba += 2, abajo += 2) {
      const a = pixeles[arriba]!;
      const b = pixeles[arriba + 1]!;
      const c = pixeles[abajo]!;
      const d = pixeles[abajo + 1]!;
      if (a === b && a === c && a === d) {
        if (a !== liso) {
          liso = a;
          y = luz(a);
          cb = azulado(4 * (a & 255), 4 * ((a >> 8) & 255), 4 * ((a >> 16) & 255));
          cr = rojizo(4 * (a & 255), 4 * ((a >> 8) & 255), 4 * ((a >> 16) & 255));
        }
        yuv[arriba] = yuv[arriba + 1] = yuv[abajo] = yuv[abajo + 1] = y;
        yuv[u++] = cb;
        yuv[v++] = cr;
        continue;
      }
      yuv[arriba] = luz(a);
      yuv[arriba + 1] = luz(b);
      yuv[abajo] = luz(c);
      yuv[abajo + 1] = luz(d);
      // El color es la media de los cuatro: aquí se suman y al convertir se divide.
      const rojo = (a & 255) + (b & 255) + (c & 255) + (d & 255);
      const verde = ((a >> 8) & 255) + ((b >> 8) & 255) + ((c >> 8) & 255) + ((d >> 8) & 255);
      const azul = ((a >> 16) & 255) + ((b >> 16) & 255) + ((c >> 16) & 255) + ((d >> 16) & 255);
      yuv[u++] = azulado(rojo, verde, azul);
      yuv[v++] = rojizo(rojo, verde, azul);
    }
  }
  return yuv;
}

/** 128 más medio, para redondear, con cuatro píxeles sumados. */
const CENTRO = (128 << 18) + (1 << 17);

const luz = (pixel: number) =>
  (13933 * (pixel & 255) + 46871 * ((pixel >> 8) & 255) + 4732 * ((pixel >> 16) & 255) + 32768) >>
  16;

// Reciben la suma de cuatro píxeles.
const azulado = (rojo: number, verde: number, azul: number) =>
  limitar((-7509 * rojo - 25259 * verde + 32768 * azul + CENTRO) >> 18);

const rojizo = (rojo: number, verde: number, azul: number) =>
  limitar((32768 * rojo - 29763 * verde - 3005 * azul + CENTRO) >> 18);

/** El azul y el rojo puros llegan a 255,5, que no cabe en un byte. */
const limitar = (valor: number) => (valor > 255 ? 255 : valor);
