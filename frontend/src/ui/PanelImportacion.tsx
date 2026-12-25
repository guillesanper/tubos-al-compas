import { usarImportacion } from "../estado/importacion";
import { AvisoError } from "./AvisoError";
import { formatearTiempo } from "./tiempo";

/** Lo mínimo para elegir una canción y oírla. Aún no se usa en la animación. */
export function PanelImportacion() {
  const { importado, trabajo, ocupada, error, importar, cancelar } = usarImportacion();

  return (
    <section className="panel">
      <h2>Tu canción</h2>
      <p>Elige un archivo MP3, WAV, FLAC u OGG. El original no se modifica.</p>
      {error && <AvisoError error={error} />}
      {!ocupada && trabajo?.estado === "cancelado" && <p role="status">Importación cancelada.</p>}
      {importado && !ocupada && (
        <>
          <p className="guardado">
            <strong>{importado.nombre}</strong> ({formatearTiempo(importado.duracion)})
          </p>
          <audio controls src={importado.audio} aria-label={importado.nombre} />
        </>
      )}
      {ocupada && trabajo ? (
        <>
          <div className="avance">
            <progress aria-label="Progreso" value={trabajo.progreso} />
            <span role="status">{trabajo.mensaje}</span>
          </div>
          <button type="button" className="secundario" onClick={() => void cancelar()}>
            Cancelar
          </button>
        </>
      ) : (
        <button type="button" disabled={ocupada} onClick={() => void importar()}>
          Elegir canción…
        </button>
      )}
    </section>
  );
}
