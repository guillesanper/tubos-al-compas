import { useEffect } from "react";
import { usarAplicacion } from "../estado/aplicacion";
import { AvisoError } from "./AvisoError";
import { BarraProyecto } from "./BarraProyecto";
import { PanelCancion } from "./PanelCancion";
import { PanelNotas } from "./PanelNotas";
import { PanelProgramas } from "./PanelProgramas";
import { PanelRitmo } from "./PanelRitmo";
import { PanelVideo } from "./PanelVideo";

export function Aplicacion() {
  const aplicacion = usarAplicacion((estado) => estado.aplicacion);
  const error = usarAplicacion((estado) => estado.error);
  const conectar = usarAplicacion((estado) => estado.conectar);

  useEffect(() => {
    void conectar();
  }, [conectar]);

  return (
    <main>
      <header>
        <h1>Tubos al compás</h1>
        <p role="status">
          {aplicacion ? `Versión ${aplicacion.version} en ${aplicacion.sistema}` : "Conectando…"}
        </p>
      </header>
      {error && <AvisoError error={error} />}
      {aplicacion && <BarraProyecto />}
      {aplicacion && <PanelCancion />}
      {aplicacion && <PanelRitmo />}
      {aplicacion && <PanelNotas />}
      {aplicacion && <PanelVideo />}
      {aplicacion && <PanelProgramas />}
    </main>
  );
}
