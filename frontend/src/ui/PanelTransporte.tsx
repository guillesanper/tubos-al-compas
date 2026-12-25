import { usarImportacion } from "../estado/importacion";
import { SEMITONOS_MAXIMOS, usarTransporte } from "../estado/transporte";
import type { VarianteTransporte } from "../puente/contratos";
import { Avance } from "./Avance";
import { AvisoError } from "./AvisoError";
import { Comparacion } from "./Comparacion";
import { enSemitonos } from "../estado/semitonos";
import { formatearTiempo } from "./tiempo";

const VARIANTES: readonly { id: VarianteTransporte; nombre: string }[] = [
  { id: "r3", nombre: "Fina" },
  { id: "r3_formantes", nombre: "Fina, conservando el timbre" },
  { id: "r2", nombre: "Rápida" },
];

/** Elegir una canción, cambiarla de tono, compararla con la original y guardarla. */
export function PanelTransporte() {
  const { cancion, fase, error } = usarTransporte();
  const { elegirCancion } = usarTransporte.getState();
  const importacion = usarImportacion();
  const parada = fase === "parada";
  const importando = importacion.ocupada && importacion.trabajo;

  return (
    <section className="panel" aria-labelledby="titulo-transporte">
      <h2 id="titulo-transporte">Tu canción</h2>
      {cancion ? (
        <p className="guardado">
          <strong>{cancion.nombre}</strong> ({formatearTiempo(cancion.duracion)})
        </p>
      ) : (
        <p>Elige un archivo MP3, WAV, FLAC u OGG. El original no se modifica.</p>
      )}
      {parada && importacion.error && <AvisoError error={importacion.error} />}
      {parada && !importacion.error && importacion.trabajo?.estado === "cancelado" && (
        <p role="status">Importación cancelada.</p>
      )}
      {fase === "eligiendo" && (importando || importacion.trabajo?.estado === "completado") && (
        <Avance
          progreso={importacion.trabajo!.progreso}
          mensaje={importando ? importacion.trabajo!.mensaje : "Abriendo la canción"}
          cancelar={importando ? () => void importacion.cancelar() : undefined}
        />
      )}
      {!(fase === "eligiendo" && importando) && (
        <button
          type="button"
          className={cancion ? "secundario" : undefined}
          disabled={!parada}
          onClick={() => void elegirCancion()}
        >
          {cancion ? "Elegir otra canción…" : "Elegir canción…"}
        </button>
      )}
      {error && <AvisoError error={error} />}
      {cancion && fase !== "eligiendo" && (
        <>
          <AjustesTransporte />
          <Comparacion />
        </>
      )}
    </section>
  );
}

function AjustesTransporte() {
  const { semitonos, variante, resultado, fase, trabajo, cancelado } = usarTransporte();
  const { ajustar, transportar, cancelar, restaurar } = usarTransporte.getState();
  const parada = fase === "parada";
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
      {fase === "transportando" ? (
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
    </>
  );
}
