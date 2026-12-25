import { type RefObject, useEffect, useState } from "react";

export interface Tamano {
  /** En píxeles reales de la pantalla. */
  ancho: number;
  alto: number;
  /** Los que hay en cada píxel de CSS. */
  escala: number;
}

/** El tamaño de un lienzo. Es 0 hasta que se conoce. */
export function usarTamano(refLienzo: RefObject<HTMLCanvasElement | null>): Tamano {
  const [tamano, ponerTamano] = useState<Tamano>({ ancho: 0, alto: 0, escala: 1 });
  useEffect(() => {
    const observador = new ResizeObserver(([entrada]) => {
      const { inlineSize, blockSize } = entrada!.devicePixelContentBoxSize[0]!;
      const escala = inlineSize / entrada!.contentBoxSize[0]!.inlineSize;
      ponerTamano({ ancho: inlineSize, alto: blockSize, escala });
    });
    observador.observe(refLienzo.current!, { box: "device-pixel-content-box" });
    return () => observador.disconnect();
  }, [refLienzo]);
  return tamano;
}
