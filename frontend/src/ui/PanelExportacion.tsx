import { usarExportacion } from "../estado/exportacion";
import { avisarSinTubo, usarSinTubo } from "../estado/notas";
import { enSemitonos } from "../estado/semitonos";
import { usarTransporte } from "../estado/transporte";
import { FOTOGRAMAS_POR_SEGUNDO, RESOLUCIONES } from "../exportador/formato";
import { AvisoError } from "./AvisoError";

const enMiles = new Intl.NumberFormat("es");
const enPorcentaje = new Intl.NumberFormat("es", { style: "percent" });
const enMegas = new Intl.NumberFormat("es", { maximumFractionDigits: 1 });

export function PanelExportacion() {
  const { formato, fase, cancelada, guardado, error } = usarExportacion();
  const { elegirFormato, exportar } = usarExportacion.getState();

  const resultado = usarTransporte((estado) =>
    estado.version === "transportada" ? estado.resultado : null,
  );
  const parada = fase === "parada";
  const sinTubo = usarSinTubo();

  return (
    <section className="panel" aria-labelledby="titulo-exportacion">
      <h2 id="titulo-exportacion">Exportar vídeo</h2>
      <p>
        Crea un MP4 con la animación, los ajustes actuales y la canción que se oye, que ahora es la{" "}
        {resultado ? `transportada (${enSemitonos(resultado.semitonos)})` : "original"}.
      </p>
      {sinTubo > 0 && <p className="atencion">{avisarSinTubo(sinTubo)}</p>}
      <div className="formato">
        <fieldset disabled={!parada}>
          <legend>Tamaño</legend>
          {RESOLUCIONES.map(({ alto }) => (
            <label key={alto}>
              <input
                type="radio"
                name="alto"
                checked={formato.alto === alto}
                onChange={() => elegirFormato({ alto })}
              />
              {alto}p
            </label>
          ))}
        </fieldset>
        <fieldset disabled={!parada}>
          <legend>Fotogramas por segundo</legend>
          {FOTOGRAMAS_POR_SEGUNDO.map((fps) => (
            <label key={fps}>
              <input
                type="radio"
                name="fps"
                checked={formato.fps === fps}
                onChange={() => elegirFormato({ fps })}
              />
              {fps}
            </label>
          ))}
        </fieldset>
      </div>
      {(fase === "video" || fase === "union") && <Avance />}
      {parada && error && <AvisoError error={error} />}
      {parada && cancelada && (
        <p role="status">Exportación cancelada. No se ha guardado ningún vídeo.</p>
      )}
      {parada && guardado && (
        <p role="status" className="guardado">
          <strong>Vídeo guardado</strong> ({enMegas.format(guardado.tamano / 1e6)} MB)
          <br />
          {guardado.ruta}
        </p>
      )}
      {(parada || fase === "destino") && (
        <button type="button" disabled={!parada} onClick={() => void exportar()}>
          Exportar vídeo…
        </button>
      )}
    </section>
  );
}

function Avance() {
  const { fase, fotogramas, via, union, cancelando, cancelar } = usarExportacion();
  const { hechos, total } = fotogramas;
  const progreso = union?.progreso ?? 0;

  return (
    <>
      <div className="partes">
        <span id="parte-imagen">1. Imagen</span>
        <progress aria-labelledby="parte-imagen" value={total ? hechos / total : 0} />
        <span className="cuenta">
          {total ? `${enMiles.format(hechos)} de ${enMiles.format(total)}` : "Preparando"}
        </span>
        <span id="parte-audio">2. Audio y archivo final</span>
        <progress aria-labelledby="parte-audio" value={progreso} />
        <span className="cuenta">
          {fase === "union" ? enPorcentaje.format(progreso) : "En espera"}
        </span>
      </div>
      {fase === "video" && via === "ffmpeg" && (
        <p role="status">
          Este equipo no puede crear el vídeo por la vía rápida. Se usa FFmpeg, que puede tardar más.
        </p>
      )}
      <button
        type="button"
        className="secundario"
        disabled={cancelando}
        onClick={cancelar}
      >
        {cancelando ? "Cancelando…" : "Cancelar"}
      </button>
    </>
  );
}
