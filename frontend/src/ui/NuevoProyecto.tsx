import { usarNuevo } from "../estado/nuevo";
import { usarProyecto } from "../estado/proyecto";
import { AvisoError } from "./AvisoError";
import { AvancePreparacion } from "./AvancePreparacion";
import { Dialogo } from "./Dialogo";
import { ElegirCompas } from "./ElegirCompas";

/** Lo que hace falta para empezar: el nombre, la canción y su compás. */
export function NuevoProyecto() {
  const { abierto, nombre, cancion, compas, error } = usarNuevo();
  const { cerrar, ponerNombre, ponerCompas, elegirCancion, crear } = usarNuevo.getState();
  const abriendo = usarProyecto((estado) => estado.abriendo);
  const errorAlAbrir = usarProyecto((estado) => estado.error);
  const cancelado = usarProyecto((estado) => estado.trabajo?.estado === "cancelado");
  const visible = error ?? errorAlAbrir;

  return (
    <Dialogo abierto={abierto} titulo="nuevo-proyecto" alCancelar={cerrar}>
      <h2 id="nuevo-proyecto">Nuevo proyecto</h2>
      <form
        className="formulario"
        onSubmit={(evento) => {
          evento.preventDefault();
          void crear();
        }}
      >
        <label className="campo">
          <span>Nombre</span>
          <input
            type="text"
            maxLength={200}
            value={nombre}
            disabled={abriendo}
            aria-describedby="ayuda-nombre"
            onChange={(evento) => ponerNombre(evento.target.value)}
          />
        </label>
        <p id="ayuda-nombre" className="ayuda">
          Sale como título en el vídeo. Lo puedes cambiar después.
        </p>
        <div className="campo">
          <span>Canción</span>
          <div className="eleccion">
            <button
              type="button"
              className="secundario"
              disabled={abriendo}
              onClick={() => void elegirCancion()}
            >
              {cancion ? "Cambiar canción…" : "Elegir canción…"}
            </button>
            <span role="status">{cancion?.archivo ?? "MP3, WAV, FLAC u OGG"}</span>
          </div>
        </div>
        <div className="formato">
          <ElegirCompas
            nombre="compas-nuevo"
            elegido={compas}
            desactivado={abriendo}
            alElegir={ponerCompas}
          />
        </div>
        <p className="ayuda">
          Si no lo sabes, deja 4/4: es el más corriente. El tempo se busca solo al crear el
          proyecto.
        </p>
        {visible && <AvisoError error={visible} />}
        {!abriendo && cancelado && <p role="status">Importación cancelada.</p>}
        {abriendo ? (
          <AvancePreparacion />
        ) : (
          <div className="botones">
            <button type="submit" disabled={!cancion}>
              Crear proyecto
            </button>
            <button type="button" className="secundario" onClick={cerrar}>
              Cancelar
            </button>
          </div>
        )}
      </form>
    </Dialogo>
  );
}
