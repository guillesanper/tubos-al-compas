import { type RefObject, useEffect } from "react";
import { usarGrabacion } from "../estado/grabacion";
import { OCTAVAS } from "../piano-roll/teclas";

/** Donde se escribe o se elige con letras, o con una pregunta abierta, no se toca el piano. */
const DONDE_NO = "input[type=text], select, dialog";

/**
 * Las teclas del ordenador tocan el piano mientras se usa el piano roll. Al grabar, también
 * si se está en otra parte.
 */
export function usarTeclasDePiano(marco: RefObject<HTMLElement | null>): void {
  useEffect(() => {
    const control = new AbortController();
    const { signal } = control;
    const alApretar = (evento: KeyboardEvent) => {
      const { ctrlKey, altKey, metaKey, repeat, code, timeStamp, target } = evento;
      const { grabando, pulsar, cambiarOctava } = usarGrabacion.getState();
      if (ctrlKey || altKey || metaKey) return;
      if (!grabando && document.activeElement !== marco.current) return;
      if (target instanceof Element && target.closest(DONDE_NO)) return;
      if (repeat) return;
      const octavas = OCTAVAS[code];
      if (octavas) cambiarOctava(octavas);
      else pulsar(code, timeStamp);
    };
    const { soltar, soltarTodas } = usarGrabacion.getState();
    window.addEventListener("keydown", alApretar, { signal });
    window.addEventListener("keyup", (evento) => soltar(evento.code, evento.timeStamp), { signal });
    // Si se cambia de ventana, no llega el aviso de que se han soltado.
    window.addEventListener("blur", soltarTodas, { signal });
    return () => {
      control.abort();
      soltarTodas();
    };
  }, [marco]);
}
