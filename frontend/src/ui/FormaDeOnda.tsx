import { type KeyboardEvent, type PointerEvent, useEffect, useRef, useState } from "react";
import { leerPosicion, usarReproduccion } from "../estado/reproduccion";
import type { Escena } from "../puente/contratos";
import {
  ampliar,
  ANCHO_MINIMO,
  type DatosOnda,
  dibujarOnda,
  encajar,
  seguir,
  type Vista,
} from "../ritmo/onda";
import { formatearInstante } from "./tiempo";

/** Segundos que se mueve el cursor con cada flecha. */
const PASO = 0.01;
const PASO_LARGO = 0.25;

/** La canción entera o un trozo ampliado, con los compases y un cursor para marcar. */
export function FormaDeOnda({ onda, escena }: { onda: DatosOnda; escena: Escena }) {
  const marcha = usarReproduccion((estado) => estado.marcha);
  const pausa = usarReproduccion((estado) => estado.pausa);
  const { reproducir, pausar, buscar } = usarReproduccion.getState();
  const { duracion, pulsos, compases } = escena;
  const [vista, ponerVista] = useState<Vista>({ desde: 0, ancho: duracion });
  const [tamano, ponerTamano] = useState({ ancho: 0, alto: 0, escala: 1 });
  const refLienzo = useRef<HTMLCanvasElement>(null);
  const refCursor = useRef<HTMLDivElement>(null);
  const refMarco = useRef<HTMLDivElement>(null);
  const refTiempo = useRef<HTMLSpanElement>(null);
  const sonando = marcha === "en_marcha";

  useEffect(() => {
    const observador = new ResizeObserver(([entrada]) => {
      const { inlineSize, blockSize } = entrada!.devicePixelContentBoxSize[0]!;
      const escala = inlineSize / entrada!.contentBoxSize[0]!.inlineSize;
      ponerTamano({ ancho: inlineSize, alto: blockSize, escala });
    });
    observador.observe(refLienzo.current!, { box: "device-pixel-content-box" });
    return () => observador.disconnect();
  }, []);

  // La onda solo se dibuja cuando cambia lo que se ve. El cursor va aparte, encima.
  useEffect(() => {
    if (!tamano.ancho) return;
    const lienzo = refLienzo.current!;
    lienzo.width = tamano.ancho;
    lienzo.height = tamano.alto;
    dibujarOnda(lienzo.getContext("2d")!, onda, { pulsos, compases }, vista, tamano.escala);
  }, [tamano, onda, pulsos, compases, vista]);

  useEffect(() => {
    let pedido = 0;
    const pintar = () => {
      const t = Math.max(0, leerPosicion());
      const visible = seguir(vista, t, duracion);
      if (visible !== vista) ponerVista(visible);
      const parte = (t - visible.desde) / visible.ancho;
      refCursor.current!.style.left = `${parte * 100}%`;
      const instante = formatearInstante(t);
      refTiempo.current!.textContent = instante;
      refMarco.current!.setAttribute("aria-valuenow", t.toFixed(3));
      refMarco.current!.setAttribute("aria-valuetext", instante);
      if (sonando) pedido = requestAnimationFrame(pintar);
    };
    pintar();
    return () => cancelAnimationFrame(pedido);
  }, [vista, duracion, sonando, pausa, marcha]);

  const irAlPuntero = (evento: PointerEvent<HTMLDivElement>) => {
    const { left, width } = evento.currentTarget.getBoundingClientRect();
    const parte = Math.min(1, Math.max(0, (evento.clientX - left) / width));
    buscar(vista.desde + parte * vista.ancho);
  };
  const cambiarAncho = (factor: number) =>
    ponerVista(ampliar(vista, factor, Math.max(0, leerPosicion()), duracion));
  const alTeclear = (evento: KeyboardEvent) => {
    const paso = evento.shiftKey ? PASO_LARGO : PASO;
    const t = Math.max(0, leerPosicion());
    const acciones: Record<string, () => void> = {
      ArrowLeft: () => buscar(Math.max(0, t - paso)),
      ArrowRight: () => buscar(t + paso),
      Home: () => buscar(0),
      End: () => buscar(duracion),
      "+": () => cambiarAncho(2),
      "-": () => cambiarAncho(0.5),
    };
    const accion = acciones[evento.key];
    if (!accion) return;
    evento.preventDefault();
    accion();
  };

  return (
    <div className="onda">
      <div
        ref={refMarco}
        className="marco"
        role="slider"
        tabIndex={0}
        aria-label="Forma de onda"
        aria-valuemin={0}
        aria-valuemax={duracion}
        aria-valuenow={0}
        onKeyDown={alTeclear}
        onPointerDown={(evento) => {
          if (evento.button !== 0) return;
          evento.currentTarget.setPointerCapture(evento.pointerId);
          irAlPuntero(evento);
        }}
        // En marcha no se arrastra: la canción volvería a empezar con cada movimiento.
        onPointerMove={(evento) => {
          if (evento.buttons === 1 && !sonando) irAlPuntero(evento);
        }}
      >
        <canvas ref={refLienzo} />
        <div ref={refCursor} className="cursor" />
      </div>
      {vista.ancho < duracion && (
        <input
          type="range"
          aria-label="Trozo que se ve"
          min={0}
          max={duracion - vista.ancho}
          step="any"
          value={vista.desde}
          onChange={(evento) =>
            ponerVista(encajar({ ...vista, desde: evento.target.valueAsNumber }, duracion))
          }
        />
      )}
      <div className="controles">
        <button
          type="button"
          aria-label={sonando ? "Pausar la canción" : "Reproducir la canción"}
          onClick={sonando ? pausar : reproducir}
        >
          {sonando ? "Pausar" : "Reproducir"}
        </button>
        <button
          type="button"
          className="secundario"
          disabled={vista.ancho <= Math.min(ANCHO_MINIMO, duracion)}
          onClick={() => cambiarAncho(2)}
        >
          Acercar
        </button>
        <button
          type="button"
          className="secundario"
          disabled={vista.ancho >= duracion}
          onClick={() => cambiarAncho(0.5)}
        >
          Alejar
        </button>
        <span ref={refTiempo} className="tiempo" />
      </div>
      <p>
        Haz clic donde quieras situarte. Con las flechas del teclado te mueves de 10 en 10
        milisegundos.
      </p>
    </div>
  );
}
