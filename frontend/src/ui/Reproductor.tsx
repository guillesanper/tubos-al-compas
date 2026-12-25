import { useEffect, useRef, useState } from "react";
import { usarTransporte } from "../estado/transporte";
import { enSemitonos } from "../estado/semitonos";
import { usarProyecto } from "../estado/proyecto";
import { leerPosicion, usarReproduccion } from "../estado/reproduccion";
import { dibujar } from "../motor-animacion/dibujar";
import { PESOS_LEXEND } from "../motor-animacion/letra";
import type { Escena } from "../puente/contratos";
import { formatearTiempo } from "./tiempo";

export function Reproductor({ escena }: { escena: Escena }) {
  const marcha = usarReproduccion((estado) => estado.marcha);
  const pausa = usarReproduccion((estado) => estado.pausa);
  const anticipacion = usarReproduccion((estado) => estado.ajustes.anticipacion);
  const fondo = usarReproduccion((estado) => estado.ajustes.fondo);
  const imagen = usarProyecto((estado) => estado.imagen);
  const { reproducir, pausar, detener, buscar } = usarReproduccion.getState();
  const letraLista = usarLetra();
  const refLienzo = useRef<HTMLCanvasElement>(null);
  const refBarra = useRef<HTMLInputElement>(null);
  const refTiempo = useRef<HTMLSpanElement>(null);

  // El lienzo, la barra y el tiempo cambian en cada fotograma, sin pasar por React.
  useEffect(() => {
    if (!letraLista) return;
    const lienzo = refLienzo.current!;
    const barra = refBarra.current!;
    const contexto = lienzo.getContext("2d")!;

    const pintar = () => {
      const t = leerPosicion();
      dibujar(contexto, escena, t, { anticipacion, fondo, imagen });
      barra.value = String(t);
      const tiempo = `${formatearTiempo(t)} / ${formatearTiempo(escena.duracion)}`;
      if (refTiempo.current!.textContent !== tiempo) {
        refTiempo.current!.textContent = tiempo;
        barra.setAttribute("aria-valuetext", tiempo);
      }
      return t;
    };

    // El lienzo tiene los píxeles reales de la pantalla, no los de CSS.
    const observador = new ResizeObserver(([entrada]) => {
      const { inlineSize, blockSize } = entrada!.devicePixelContentBoxSize[0]!;
      if (lienzo.width === inlineSize && lienzo.height === blockSize) return;
      lienzo.width = inlineSize;
      lienzo.height = blockSize;
      pintar();
    });
    observador.observe(lienzo, { box: "device-pixel-content-box" });
    pintar();

    let pedido = 0;
    if (marcha === "en_marcha") {
      const avanzar = () => {
        if (pintar() >= escena.duracion) usarReproduccion.getState().terminar();
        else pedido = requestAnimationFrame(avanzar);
      };
      pedido = requestAnimationFrame(avanzar);
    }
    return () => {
      cancelAnimationFrame(pedido);
      observador.disconnect();
    };
  }, [letraLista, escena, anticipacion, fondo, imagen, marcha, pausa]);

  // Al arrastrar la barra se pausa, y al soltarla sigue si estaba sonando.
  const empezarArrastre = () => {
    if (marcha !== "en_marcha") return;
    pausar();
    const soltar = new AbortController();
    const seguir = () => {
      soltar.abort();
      reproducir();
    };
    window.addEventListener("pointerup", seguir, { signal: soltar.signal });
    window.addEventListener("pointercancel", seguir, { signal: soltar.signal });
  };

  return (
    <section className="reproductor" aria-label="Reproductor">
      <canvas ref={refLienzo} role="img" aria-label={`Animación de ${escena.titulo}`} />
      <div className="controles">
        {marcha === "en_marcha" ? (
          <button type="button" onClick={pausar}>
            Pausar
          </button>
        ) : (
          <button type="button" onClick={reproducir}>
            Reproducir
          </button>
        )}
        <button type="button" className="secundario" onClick={detener}>
          Detener
        </button>
        <input
          ref={refBarra}
          type="range"
          aria-label="Posición"
          min={-anticipacion}
          max={escena.duracion}
          step="any"
          defaultValue={-anticipacion}
          onPointerDown={empezarArrastre}
          onChange={(evento) => buscar(evento.target.valueAsNumber)}
        />
        <span ref={refTiempo} className="tiempo" />
      </div>
      <ElegirVersion />
    </section>
  );
}

/** Cambia entre la original y la transportada sin perder el sitio. */
function ElegirVersion() {
  const resultado = usarTransporte((estado) => estado.resultado);
  const version = usarTransporte((estado) => estado.version);
  const { escuchar } = usarTransporte.getState();
  if (!resultado) return null;

  return (
    <div className="formato">
      <fieldset>
        <legend>Escuchar</legend>
        <label>
          <input
            type="radio"
            name="version"
            checked={version === "original"}
            onChange={() => escuchar("original")}
          />
          Original
        </label>
        <label>
          <input
            type="radio"
            name="version"
            checked={version === "transportada"}
            onChange={() => escuchar("transportada")}
          />
          Transportada ({enSemitonos(resultado.semitonos)})
        </label>
      </fieldset>
    </div>
  );
}

/** Sin Lexend cargada, los primeros fotogramas saldrían con otra letra. */
function usarLetra(): boolean {
  const [lista, ponerLista] = useState(false);
  useEffect(() => {
    void Promise.all(PESOS_LEXEND.map((peso) => document.fonts.load(`${peso} 20px Lexend`)))
      .catch(console.error)
      .then(() => ponerLista(true));
  }, []);
  return lista;
}
