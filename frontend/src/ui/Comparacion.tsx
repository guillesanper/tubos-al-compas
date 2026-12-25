import { useEffect, useRef } from "react";
import { usarGuardado } from "../estado/guardado";
import { leerInstante, usarTransporte } from "../estado/transporte";
import { Avance } from "./Avance";
import { AvisoError } from "./AvisoError";
import { enSemitonos } from "../estado/semitonos";
import { formatearTiempo } from "./tiempo";

const enMegas = new Intl.NumberFormat("es", { maximumFractionDigits: 1 });

/** Reproductor que cambia entre la original y la transportada sin perder el sitio. */
export function Comparacion() {
  const { resultado, version } = usarTransporte();
  const { escuchar } = usarTransporte.getState();

  return (
    <>
      {resultado && (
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
      )}
      <Controles />
      {resultado && <Guardado />}
    </>
  );
}

function Controles() {
  const duracion = usarTransporte((estado) => estado.comparador?.duracion ?? 0);
  const sonando = usarTransporte((estado) => estado.sonando);
  const pausa = usarTransporte((estado) => estado.pausa);
  const { reproducir, pausar, detener, buscar } = usarTransporte.getState();
  const refBarra = useRef<HTMLInputElement>(null);
  const refTiempo = useRef<HTMLSpanElement>(null);

  // La barra y el tiempo cambian en cada fotograma, sin pasar por React.
  useEffect(() => {
    let pedido = 0;
    const pintar = () => {
      const t = leerInstante();
      const tiempo = `${formatearTiempo(t)} / ${formatearTiempo(duracion)}`;
      refBarra.current!.value = String(t);
      if (refTiempo.current!.textContent !== tiempo) {
        refTiempo.current!.textContent = tiempo;
        refBarra.current!.setAttribute("aria-valuetext", tiempo);
      }
      if (!sonando) return;
      if (t >= duracion) detener();
      else pedido = requestAnimationFrame(pintar);
    };
    pintar();
    return () => cancelAnimationFrame(pedido);
  }, [duracion, sonando, pausa, detener]);

  return (
    <div className="controles">
      <button type="button" onClick={sonando ? pausar : reproducir}>
        {sonando ? "Pausar" : "Reproducir"}
      </button>
      <button type="button" className="secundario" onClick={detener}>
        Detener
      </button>
      <input
        ref={refBarra}
        type="range"
        aria-label="Posición en la canción"
        min={0}
        max={duracion}
        step="any"
        defaultValue={0}
        onChange={(evento) => buscar(evento.target.valueAsNumber)}
      />
      <span ref={refTiempo} className="tiempo" />
    </div>
  );
}

function Guardado() {
  const { ocupado, trabajo, guardado, error, guardar, cancelar } = usarGuardado();

  return (
    <>
      {error && <AvisoError error={error} />}
      {!ocupado && trabajo?.estado === "cancelado" && (
        <p role="status">Guardado cancelado. No se ha creado ningún archivo.</p>
      )}
      {guardado && (
        <p role="status" className="guardado">
          <strong>Audio guardado</strong> ({enMegas.format(guardado.tamano / 1e6)} MB)
          <br />
          {guardado.ruta}
        </p>
      )}
      {ocupado && trabajo ? (
        <Avance
          progreso={trabajo.progreso}
          mensaje={trabajo.mensaje}
          cancelar={() => void cancelar()}
        />
      ) : (
        <button type="button" disabled={ocupado} onClick={() => void guardar()}>
          Guardar el audio transportado…
        </button>
      )}
    </>
  );
}
