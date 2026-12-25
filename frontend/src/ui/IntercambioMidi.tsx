import { usarGrabacion } from "../estado/grabacion";
import { usarMidi } from "../estado/midi";
import { usarProyecto } from "../estado/proyecto";
import type { Notas } from "../piano-roll/edicion";
import type { Ritmo } from "../puente/contratos";
import { Avance } from "./Avance";
import { AvisoError } from "./AvisoError";
import { contarNotas, describirCambios, describirExportado } from "./cambiosMidi";
import { ElegirPista } from "./ElegirPista";
import { Lista } from "./Lista";

/** Llevar las notas a otro programa o traerlas de él, en un archivo MIDI. */
export function IntercambioMidi({ notas, ritmo }: { notas: Notas; ritmo: Ritmo }) {
  const { ocupado, trabajo, error, importado, exportado } = usarMidi();
  const { elegirArchivo, exportar, cancelar } = usarMidi.getState();
  const abriendo = usarProyecto((estado) => estado.abriendo);
  const grabando = usarGrabacion((estado) => estado.grabando);
  const apagado = ocupado !== null || abriendo || grabando;

  return (
    <>
      <div className="botones">
        <button
          type="button"
          className="secundario"
          disabled={apagado}
          onClick={() => void elegirArchivo()}
        >
          Importar MIDI…
        </button>
        <button
          type="button"
          className="secundario"
          disabled={apagado || !notas.length}
          onClick={() => void exportar()}
        >
          Exportar MIDI…
        </button>
      </div>
      {ocupado === "leyendo" && trabajo && trabajo.estado !== "completado" && (
        <Avance
          progreso={trabajo.progreso}
          mensaje={trabajo.mensaje}
          cancelar={() => void cancelar()}
        />
      )}
      {!ocupado && trabajo?.estado === "cancelado" && <p role="status">Importación cancelada.</p>}
      {error && <AvisoError error={error} />}
      {importado && (
        <div role="status" className="resultado">
          <p>
            <strong>
              {importado.notas === 1 ? "Importada" : "Importadas"} {contarNotas(importado.notas)}
            </strong>{" "}
            de «{importado.archivo}». Están elegidas, por si quieres moverlas.
          </p>
          <Lista frases={describirCambios(importado.cambios)} />
        </div>
      )}
      {exportado && (
        <div role="status" className="resultado">
          <p>
            <strong>
              {exportado.notas === 1 ? "Exportada" : "Exportadas"} {contarNotas(exportado.notas)}
            </strong>
            , como suenan ahora.
            <br />
            {exportado.ruta}
          </p>
          <Lista frases={describirExportado(exportado)} />
        </div>
      )}
      <ElegirPista notas={notas} ritmo={ritmo} />
    </>
  );
}
