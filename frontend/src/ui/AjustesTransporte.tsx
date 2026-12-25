import { enSemitonos } from "../estado/semitonos";
import { SEMITONOS_MAXIMOS, usarTransporte } from "../estado/transporte";
import type { VarianteTransporte } from "../puente/contratos";
import { Avance } from "./Avance";
import { AvisoError } from "./AvisoError";
import { GuardarAudio } from "./GuardarAudio";

const VARIANTES: readonly { id: VarianteTransporte; nombre: string }[] = [
  { id: "r3", nombre: "Fina" },
  { id: "r3_formantes", nombre: "Fina, conservando el timbre" },
  { id: "r2", nombre: "Rápida" },
];

/** Cambiar la canción de tono y guardar el audio que sale. */
export function AjustesTransporte() {
  const { semitonos, variante, resultado, transportando, trabajo, cancelado, error } = usarTransporte();
  const { ajustar, transportar, cancelar, restaurar } = usarTransporte.getState();
  const parada = !transportando;
  // Antes de conocer el trabajo, o cuando ya ha terminado, el botón no haría nada.
  const sePuedeCancelar = trabajo !== null && trabajo.estado !== "completado";
  const yaHecho =
    semitonos === (resultado?.semitonos ?? 0) &&
    (semitonos === 0 || variante === resultado?.variante);

  return (
    <>
      <label className="ajuste">
        <span>Tono</span>
        <output>{enSemitonos(semitonos)}</output>
        <input
          type="range"
          aria-label="Tono"
          min={-SEMITONOS_MAXIMOS}
          max={SEMITONOS_MAXIMOS}
          step={1}
          value={semitonos}
          disabled={!parada}
          aria-valuetext={enSemitonos(semitonos)}
          onChange={(evento) => ajustar({ semitonos: evento.target.valueAsNumber })}
        />
      </label>
      <div className="formato">
        <fieldset disabled={!parada} aria-describedby="ayuda-variante">
          <legend>Calidad</legend>
          {VARIANTES.map(({ id, nombre }) => (
            <label key={id}>
              <input
                type="radio"
                name="variante"
                checked={variante === id}
                onChange={() => ajustar({ variante: id })}
              />
              {nombre}
            </label>
          ))}
        </fieldset>
      </div>
      <p id="ayuda-variante">
        La rápida tarda menos, pero suele sonar peor. Conservar el timbre puede ayudar si hay voces.
      </p>
      {error && <AvisoError error={error} />}
      {transportando ? (
        <Avance
          progreso={trabajo?.progreso ?? 0}
          mensaje={
            trabajo?.estado === "completado"
              ? "Abriendo el resultado"
              : (trabajo?.mensaje ?? "En espera")
          }
          cancelar={sePuedeCancelar ? () => void cancelar() : undefined}
        />
      ) : (
        <div className="botones">
          <button type="button" disabled={yaHecho} onClick={() => void transportar()}>
            Transportar
          </button>
          <button
            type="button"
            className="secundario"
            disabled={!resultado && semitonos === 0}
            onClick={restaurar}
          >
            Restaurar el original
          </button>
        </div>
      )}
      {parada && cancelado && <p role="status">Transporte cancelado.</p>}
      {resultado && <GuardarAudio />}
    </>
  );
}
