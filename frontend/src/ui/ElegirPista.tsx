import { encajar, usarMidi } from "../estado/midi";
import { leerLimites } from "../estado/notas";
import { usarProyecto } from "../estado/proyecto";
import type { Notas } from "../piano-roll/edicion";
import type { MidiLeido, Ritmo } from "../puente/contratos";
import { contarNotas, describirCambios, describirPista, describirRitmo } from "./cambiosMidi";
import { Dialogo } from "./Dialogo";
import { Lista } from "./Lista";

interface Propiedades {
  /** Las que ya hay escritas. */
  notas: Notas;
  ritmo: Ritmo;
}

/** Qué pista se importa de un archivo MIDI y qué se hace con las notas que ya hay. */
export function ElegirPista({ notas, ritmo }: Propiedades) {
  const { leido, elegida, pista } = usarMidi();
  const { cerrar, elegirPista, importar } = usarMidi.getState();
  const semitonos = usarProyecto((estado) => estado.semitonos);
  const limites = leerLimites();
  const encajadas = pista && limites && encajar(pista, limites, semitonos);
  const cuantas = encajadas?.nuevas.length ?? 0;

  return (
    <Dialogo abierto={leido !== null} titulo="elegir-pista" ancho alCancelar={cerrar}>
      {leido && (
        <>
          <h2 id="elegir-pista">Importar notas</h2>
          <p>
            De «{leido.nombre}». Se colocan desde el compás 1 y van con el tempo de tu canción, no con el
            del archivo.
          </p>
          <div className="columnas">
            <fieldset>
              <legend>Pista</legend>
              {leido.pistas.map((ficha, i) => (
                <label key={i}>
                  <input
                    type="radio"
                    name="pista"
                    checked={i === elegida}
                    disabled={!ficha.notas || !ficha.cabe}
                    onChange={() => void elegirPista(i)}
                  />
                  <span>{ficha.nombre}</span>
                  <small>{describirPista(ficha, leido.maximo)}</small>
                </label>
              ))}
            </fieldset>
            <Resultado leido={leido} encajadas={encajadas} ritmo={ritmo} />
          </div>
          {notas.length > 0 && (
            <p>
              Ya hay {contarNotas(notas.length)}. ¿Las sustituyes, o añades estas a las que hay?
            </p>
          )}
          <div className="botones">
            <button type="button" disabled={!cuantas} onClick={() => importar("sustituir")}>
              {notas.length ? "Sustituir" : "Importar"}
            </button>
            {notas.length > 0 && (
              <button type="button" disabled={!cuantas} onClick={() => importar("anadir")}>
                Añadir
              </button>
            )}
            <button type="button" className="secundario" onClick={cerrar}>
              Cancelar
            </button>
          </div>
        </>
      )}
    </Dialogo>
  );
}

/** Lo que saldría de la pista elegida, antes de decidir. */
function Resultado({
  leido,
  encajadas,
  ritmo,
}: {
  leido: MidiLeido;
  encajadas: ReturnType<typeof encajar> | null;
  ritmo: Ritmo;
}) {
  const cuantas = encajadas?.nuevas.length;
  return (
    <div role="status" className="resultado">
      {encajadas && (
        <>
          <p>
            {cuantas ? (
              <>
                {cuantas === 1 ? "Se importa " : "Se importan "}
                <strong>{contarNotas(cuantas)}</strong>.
              </>
            ) : (
              <strong>No se puede importar ninguna nota de esta pista.</strong>
            )}
          </p>
          <Lista
            frases={[
              ...describirCambios({ ...encajadas, pisadas: 0 }),
              ...describirRitmo(leido, ritmo),
            ]}
          />
        </>
      )}
      {!leido.pistas.some(({ notas, cabe }) => notas && cabe) && (
        <p>
          <strong>Ninguna pista se puede importar:</strong> tienen demasiadas notas. Divídelas con otro
          programa.
        </p>
      )}
    </div>
  );
}
