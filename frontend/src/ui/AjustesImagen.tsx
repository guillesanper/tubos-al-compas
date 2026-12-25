import { usarImagen } from "../estado/imagen";
import { usarProyecto } from "../estado/proyecto";
import type { Fondo } from "../motor-animacion/temas";
import { Avance } from "./Avance";
import { AvisoError } from "./AvisoError";

/** Con cada fondo, lo que hace el control y lo que conviene hacer si algo no se lee. */
const VELOS: Record<Fondo, { nombre: string; ayuda: string }> = {
  oscuro: { nombre: "Oscurecer la imagen", ayuda: "Súbelo si no se leen bien las líneas o el título." },
  blanco: { nombre: "Aclarar la imagen", ayuda: "Súbelo si no se leen bien las líneas o el título." },
};

/** Poner una foto detrás de los tubos, cambiarla, quitarla y ajustarla para que se lea todo. */
export function AjustesImagen({ fondo }: { fondo: Fondo }) {
  const imagen = usarProyecto((estado) => estado.imagen);
  const { eligiendo, trabajo, error } = usarImagen();
  const { elegir, cancelar, quitar, ajustarVelo } = usarImagen.getState();
  const { nombre, ayuda } = VELOS[fondo];

  return (
    <div className="imagen" role="group" aria-labelledby="titulo-imagen">
      <h3 id="titulo-imagen">Imagen de fondo</h3>
      {imagen ? (
        <p className="nombre">{imagen.nombre}</p>
      ) : (
        <small>PNG, JPG o WebP. Rellena el vídeo y se recorta lo que sobra.</small>
      )}
      {imagen?.animada && <small>Es animada: se usa solo su primer fotograma.</small>}
      {imagen && (
        <label className="ajuste">
          <span>{nombre}</span>
          <output>{Math.round(imagen.velo * 100)} %</output>
          <input
            type="range"
            min={0}
            max={100}
            step={5}
            value={Math.round(imagen.velo * 100)}
            aria-label={nombre}
            aria-describedby="ayuda-velo"
            onChange={(evento) => ajustarVelo(evento.target.valueAsNumber / 100)}
          />
          <small id="ayuda-velo">{ayuda}</small>
        </label>
      )}
      {error && <AvisoError error={error} />}
      {eligiendo && trabajo ? (
        <Avance
          progreso={trabajo.progreso}
          mensaje={trabajo.mensaje}
          cancelar={trabajo.estado === "completado" ? undefined : () => void cancelar()}
        />
      ) : (
        <div className="botones">
          <button
            type="button"
            className="secundario"
            disabled={eligiendo}
            onClick={() => void elegir()}
          >
            {imagen ? "Cambiar imagen…" : "Elegir imagen…"}
          </button>
          {imagen && (
            <button type="button" className="secundario" disabled={eligiendo} onClick={quitar}>
              Quitar imagen
            </button>
          )}
        </div>
      )}
    </div>
  );
}
