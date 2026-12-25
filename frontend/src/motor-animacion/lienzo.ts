/** Lienzos auxiliares: lo que no cambia de un fotograma a otro se dibuja una sola vez. */

export type Contexto2D = CanvasRenderingContext2D | OffscreenCanvasRenderingContext2D;

/** Pone un dibujo ya hecho, desplazado `dy` hacia abajo. */
export type Pieza = (contexto: Contexto2D, dy?: number) => void;

export interface Zona {
  x: number;
  y: number;
  ancho: number;
  alto: number;
}

/**
 * Guarda lo que dibuja `pintar`, que usa las mismas coordenadas que el lienzo final y no puede
 * salirse de `zona`. Donde no hay OffscreenCanvas se vuelve a dibujar cada vez.
 *
 * `enMemoria` tiene que coincidir con el lienzo final: si uno está en la tarjeta gráfica y el
 * otro no, cada copia pasa de un sitio al otro y es muy lenta.
 */
export function crearPieza(
  zona: Zona,
  enMemoria: boolean,
  pintar: (contexto: Contexto2D) => void,
): Pieza {
  if (typeof OffscreenCanvas === "undefined") {
    return (contexto, dy = 0) => {
      contexto.save();
      contexto.translate(0, dy);
      pintar(contexto);
      contexto.restore();
    };
  }
  // En píxeles enteros, para que al copiarla no se emborrone.
  const x = Math.floor(zona.x);
  const y = Math.floor(zona.y);
  const lienzo = new OffscreenCanvas(
    Math.max(1, Math.ceil(zona.x + zona.ancho) - x),
    Math.max(1, Math.ceil(zona.y + zona.alto) - y),
  );
  const suyo = lienzo.getContext("2d", { willReadFrequently: enMemoria })!;
  suyo.translate(-x, -y);
  pintar(suyo);
  return (contexto, dy = 0) => contexto.drawImage(lienzo, x, y + dy);
}

/** Si el lienzo está en la memoria normal y no en la de la tarjeta gráfica. */
export function estaEnMemoria(contexto: Contexto2D): boolean {
  // Los tipos aún no lo tienen en el contexto de OffscreenCanvas, y puede no estar.
  const { getContextAttributes } = contexto as Partial<CanvasRenderingContext2D>;
  return getContextAttributes?.call(contexto as CanvasRenderingContext2D)?.willReadFrequently ?? false;
}
