import { usarReproduccion } from "../estado/reproduccion";
import { AjustesImagen } from "./AjustesImagen";
import { type Fondo, FONDOS } from "../motor-animacion/temas";

const NOMBRES: Record<Fondo, string> = { oscuro: "Oscuro", blanco: "Blanco" };

const enSegundos = new Intl.NumberFormat("es", { minimumFractionDigits: 2 });

export function AjustesReproduccion() {
  const { anticipacion, fondo, latencia } = usarReproduccion((estado) => estado.ajustes);
  const ajustar = usarReproduccion((estado) => estado.ajustar);

  return (
    <section className="panel">
      <h2>Ajustes</h2>
      <fieldset className="opciones">
        <legend>Fondo</legend>
        {FONDOS.map((opcion) => (
          <label key={opcion}>
            <input
              type="radio"
              name="fondo"
              checked={fondo === opcion}
              onChange={() => ajustar({ fondo: opcion })}
            />
            {NOMBRES[opcion]}
          </label>
        ))}
      </fieldset>
      <AjustesImagen fondo={fondo} />
      <label className="ajuste">
        <span>Anticipación</span>
        <output>{enSegundos.format(anticipacion)} s</output>
        <input
          type="range"
          min={1}
          max={5}
          step={0.25}
          value={anticipacion}
          aria-describedby="ayuda-anticipacion"
          onChange={(evento) => ajustar({ anticipacion: evento.target.valueAsNumber })}
        />
        <small id="ayuda-anticipacion">Lo que tarda en caer cada bloque.</small>
      </label>
      <label className="ajuste">
        <span>Latencia</span>
        <output>{Math.round(latencia * 1000)} ms</output>
        <input
          type="range"
          min={-200}
          max={500}
          step={10}
          value={Math.round(latencia * 1000)}
          aria-describedby="ayuda-latencia"
          onChange={(evento) => ajustar({ latencia: evento.target.valueAsNumber / 1000 })}
        />
        <small id="ayuda-latencia">
          Súbela si los bloques llegan antes que el sonido. Bájala si llegan después.
        </small>
      </label>
    </section>
  );
}
