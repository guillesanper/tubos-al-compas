import { useEffect } from "react";
import { usarGrabacion } from "../estado/grabacion";
import {
  ENTRE_CLICS,
  QUE_CUENTAN,
  RETRASO_MAXIMO,
  RETRASO_MINIMO,
  usarRetraso,
} from "../estado/retraso";
import { BASE_MAXIMA, BASE_MINIMA } from "../piano-roll/teclas";
import { nombrar } from "../piano-roll/nombres";

/** Qué teclas tocan, en qué octava, y el ajuste del retraso. */
export function AyudaGrabar() {
  const base = usarGrabacion((estado) => estado.base);
  const retraso = usarGrabacion((estado) => estado.retraso);
  const { cambiarOctava, ponerRetraso } = usarGrabacion.getState();

  return (
    <details className="ayuda">
      <summary>Tocar y grabar con las teclas del ordenador</summary>
      <p>
        Haz clic en el piano roll. La fila de la A a la Ñ son las teclas blancas, y la de encima, las
        negras. Las letras se ven en el piano de la izquierda.
      </p>
      <div className="botones">
        <button
          type="button"
          className="secundario"
          disabled={base <= BASE_MINIMA}
          onClick={() => cambiarOctava(-1)}
        >
          Teclas más graves (Z)
        </button>
        <button
          type="button"
          className="secundario"
          disabled={base >= BASE_MAXIMA}
          onClick={() => cambiarOctava(1)}
        >
          Teclas más agudas (X)
        </button>
        <span role="status">
          Suenan de {nombrar(base)} a {nombrar(base + 16)}.
        </span>
      </div>
      <p>
        «Grabar tocando» cuenta un compás y empieza en el compás del cursor o, si se repite un trozo, en
        el trozo: lo que tocas en una vuelta se oye en la siguiente. Se termina con el botón o con la
        barra espaciadora. Un solo «Deshacer» quita la toma entera.
      </p>
      <label className="ajuste">
        <span>Retraso al tocar</span>
        <output>{Math.round(retraso * 1000)} ms</output>
        <input
          type="range"
          min={RETRASO_MINIMO * 1000}
          max={RETRASO_MAXIMO * 1000}
          step={5}
          value={Math.round(retraso * 1000)}
          aria-describedby="ayuda-retraso"
          onChange={(evento) => ponerRetraso(evento.target.valueAsNumber / 1000)}
        />
        <small id="ayuda-retraso">
          Súbelo si las notas quedan más tarde de donde las tocas. Se suma a la latencia.
        </small>
      </label>
      <Medir />
    </details>
  );
}

const RESULTADOS = {
  medido: "Medido y puesto.",
  pocas: "Han sido pocas pulsaciones. Repítelo pulsando con todos los clics.",
  irregular: "Las pulsaciones han salido muy desiguales, y no se ha cambiado nada. Repítelo.",
} as const;

function Medir() {
  const { midiendo, golpes, resultado, medir, dejar } = usarRetraso();

  useEffect(() => {
    if (!midiendo) return;
    const control = new AbortController();
    const opciones = { signal: control.signal, capture: true };
    const atender = (evento: KeyboardEvent) => {
      if (evento.ctrlKey || evento.altKey || evento.metaKey || evento.key === "Tab") return;
      // La barra espaciadora no pulsa el botón, ni las letras tocan el piano.
      evento.preventDefault();
      evento.stopPropagation();
      if (evento.type !== "keydown" || evento.repeat) return;
      if (evento.key === "Escape") dejar();
      else usarRetraso.getState().pulsar(evento.timeStamp);
    };
    window.addEventListener("keydown", atender, opciones);
    window.addEventListener("keyup", atender, opciones);
    return () => {
      control.abort();
      dejar();
    };
  }, [midiendo, dejar]);

  return (
    <div className="botones">
      <button type="button" className="secundario" onClick={midiendo ? dejar : medir}>
        {midiendo ? "Dejar de medir" : "Medir el retraso"}
      </button>
      <span role="status">
        {midiendo
          ? `Pulsa la barra espaciadora con cada clic. Los cuatro primeros no cuentan. ${golpes.length} de ${QUE_CUENTAN}.`
          : resultado
            ? RESULTADOS[resultado]
            : `Suenan clics durante ${Math.round((QUE_CUENTAN + 4) * ENTRE_CLICS)} segundos, y los sigues con la barra espaciadora.`}
      </span>
    </div>
  );
}
