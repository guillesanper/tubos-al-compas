import { usarProyecto } from "../estado/proyecto";
import { AjustesReproduccion } from "./AjustesReproduccion";
import { AjustesTubos } from "./AjustesTubos";
import { PanelExportacion } from "./PanelExportacion";
import { Reproductor } from "./Reproductor";

/** La vista previa, sus ajustes y la exportación. */
export function PanelVideo() {
  const escena = usarProyecto((estado) => estado.escena);
  if (!escena) return null;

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
