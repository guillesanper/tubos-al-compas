import { usarArchivo } from "../estado/archivo";
import { usarNuevo } from "../estado/nuevo";
import { usarProyecto } from "../estado/proyecto";
import { usarTransporte } from "../estado/transporte";
import { AvancePreparacion } from "./AvancePreparacion";
import { AvisoError } from "./AvisoError";
import { AjustesTransporte } from "./AjustesTransporte";
import { formatearTiempo } from "./tiempo";

/** La canción del proyecto: su título, su tono y la de demostración. */
export function PanelCancion() {
  const { proyecto, titulo, abriendo, trabajo, error } = usarProyecto();
  const { abrirDemostracion, cambiarTitulo } = usarProyecto.getState();
  const { conPermiso } = usarArchivo.getState();
  const guardando = usarArchivo((estado) => estado.guardando);
  const transportando = usarTransporte((estado) => estado.transportando);
  // Lo que pase al crear un proyecto se dice en su formulario.
  const creando = usarNuevo((estado) => estado.abierto);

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
          Para empezar con una canción tuya, pulsa «Nuevo proyecto». La demostración es el Himno de
          la alegría, para ocho tubos de Do a Do.
        </p>
      )}
      {!creando && error && <AvisoError error={error} />}
      {!creando && !abriendo && trabajo?.estado === "cancelado" && (
        <p role="status">Importación cancelada.</p>
      )}
      {!creando && abriendo && trabajo ? (
        <AvancePreparacion />
      ) : (
        <div className="botones">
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
