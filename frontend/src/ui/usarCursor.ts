import { useEffect, useEffectEvent, useRef } from "react";
import { leerPosicion, usarReproduccion } from "../estado/reproduccion";
import { seguir, type Vista } from "../ritmo/onda";

/**
 * Llama a `pintar` con cada posición de la canción y pasa la página cuando se sale de la
 * vista. Si la canción no se mueve, la vista se puede llevar a otra parte.
 */
export function usarCursor(
  vista: Vista,
  ponerVista: (vista: Vista) => void,
  duracion: number,
  pintar: (t: number, vista: Vista) => void,
): void {
  const marcha = usarReproduccion((estado) => estado.marcha);
  const pausa = usarReproduccion((estado) => estado.pausa);
  const anterior = useRef<number | null>(null);
  const alAvanzar = useEffectEvent(() => {
    const t = Math.max(0, leerPosicion());
    const visible = t === anterior.current ? vista : seguir(vista, t, duracion);
    anterior.current = t;
    if (visible !== vista) ponerVista(visible);
    pintar(t, visible);
  });

  useEffect(() => {
    let pedido = 0;
    const avanzar = () => {
      alAvanzar();
      if (marcha === "en_marcha") pedido = requestAnimationFrame(avanzar);
    };
    avanzar();
    return () => cancelAnimationFrame(pedido);
  }, [vista, duracion, marcha, pausa]);
}
