import { usarArchivo } from "../estado/archivo";
import { usarProyecto } from "../estado/proyecto";
import { usarTransporte } from "../estado/transporte";
import { Avance } from "./Avance";
import { AvisoError } from "./AvisoError";
import { AjustesTransporte } from "./AjustesTransporte";
import { formatearTiempo } from "./tiempo";

/** Elegir la canción, propia o de demostración, ponerle título y cambiarla de tono. */
export function PanelCancion() {
  const { proyecto, titulo, abriendo, trabajo, error } = usarProyecto();
  const { elegirCancion, abrirDemostracion, cancelar, cambiarTitulo } = usarProyecto.getState();
  const { conPermiso } = usarArchivo.getState();
  const guardando = usarArchivo((estado) => estado.guardando);
  const transportando = usarTransporte((estado) => estado.transportando);
  // Cuando el trabajo ya ha terminado queda abrir el audio, y eso no se puede cancelar.
  const preparada = trabajo?.estado === "completado";

  return (
    <section className="panel" aria-labelledby="titulo-cancion">
      <h2 id="titulo-cancion">Canción</h2>
      {proyecto ? (
        <>
          <p className="guardado">
            <strong>{proyecto.cancion.nombre}</strong> ({formatearTiempo(proyecto.cancion.duracion)})
          </p>
          <label className="campo">
            <span>Título del vídeo</span>
            <input
              type="text"
              maxLength={200}
              value={titulo}
              onChange={(evento) => cambiarTitulo(evento.target.value)}
            />
          </label>
        </>
      ) : (
        <p>
          Elige un archivo MP3, WAV, FLAC u OGG. El original no se modifica. La demostración es el
          Himno de la alegría, para ocho tubos de Do a Do.
        </p>
      )}
      {error && <AvisoError error={error} />}
      {!abriendo && trabajo?.estado === "cancelado" && <p role="status">Importación cancelada.</p>}
      {abriendo && trabajo ? (
        <Avance
          progreso={trabajo.progreso}
          mensaje={preparada ? "Abriendo la canción" : trabajo.mensaje || "Preparando la canción"}
          cancelar={preparada ? undefined : () => void cancelar()}
        />
      ) : (
        <div className="botones">
          <button
            type="button"
            className={proyecto ? "secundario" : undefined}
            disabled={abriendo || transportando || guardando}
            onClick={() => conPermiso(elegirCancion)}
          >
            {proyecto ? "Elegir otra canción…" : "Elegir canción…"}
          </button>
          <button
            type="button"
            className="secundario"
            disabled={abriendo || transportando || guardando}
            onClick={() => conPermiso(abrirDemostracion)}
          >
            Abrir la demostración
          </button>
        </div>
      )}
      {proyecto && !abriendo && <AjustesTransporte />}
    </section>
  );
}
