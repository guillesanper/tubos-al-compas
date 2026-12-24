import { usarReproduccion } from "../estado/reproduccion";
import { AjustesReproduccion } from "./AjustesReproduccion";
import { AjustesTubos } from "./AjustesTubos";
import { AvisoError } from "./AvisoError";
import { PanelExportacion } from "./PanelExportacion";
import { Reproductor } from "./Reproductor";

export function PanelReproductor() {
  const { escena, trabajo, abriendo, error, abrirDemostracion } = usarReproduccion();

  if (escena) {
    return (
      <div className="reproduccion">
        <div className="principal">
          <Reproductor escena={escena} />
          <PanelExportacion />
        </div>
        <div className="lateral">
          <AjustesReproduccion />
          <AjustesTubos tubos={escena.tubos} />
        </div>
      </div>
    );
  }
  return (
    <section className="panel">
      <h2>Canción de demostración</h2>
      <p>El Himno de la alegría, creado en este equipo para ocho tubos de Do a Do.</p>
      {error && <AvisoError error={error} />}
      {abriendo && (
        <div className="avance">
          <progress aria-label="Progreso" value={trabajo?.progreso ?? 0} />
          <span role="status">{trabajo?.mensaje || "Preparando la canción"}</span>
        </div>
      )}
      <button type="button" disabled={abriendo} onClick={() => void abrirDemostracion()}>
        Abrir la demostración
      </button>
    </section>
  );
}
