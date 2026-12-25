import { usarArchivo } from "../estado/archivo";
import { Dialogo } from "./Dialogo";

/** Sale antes de quitar lo que hay abierto si tiene cambios sin guardar. */
export function PreguntaGuardar() {
  const abierta = usarArchivo((estado) => estado.pendiente !== null);
  const { responder } = usarArchivo.getState();

  return (
    <Dialogo
      abierto={abierta}
      titulo="pregunta-guardar"
      alCancelar={() => void responder("seguir")}
    >
      <h2 id="pregunta-guardar">Hay cambios sin guardar</h2>
      <p>Si sigues sin guardarlos, se pierden.</p>
      <div className="botones">
        <button type="button" onClick={() => void responder("guardar")}>
          Guardar y seguir
        </button>
        <button type="button" className="secundario" onClick={() => void responder("no_guardar")}>
          No guardar
        </button>
        <button type="button" className="secundario" onClick={() => void responder("seguir")}>
          Cancelar
        </button>
      </div>
    </Dialogo>
  );
}
