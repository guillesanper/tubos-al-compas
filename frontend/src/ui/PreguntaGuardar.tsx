import { useEffect, useRef } from "react";
import { usarArchivo } from "../estado/archivo";

/** Sale antes de quitar lo que hay abierto si tiene cambios sin guardar. */
export function PreguntaGuardar() {
  const abierta = usarArchivo((estado) => estado.pendiente !== null);
  const { responder } = usarArchivo.getState();
  const dialogo = useRef<HTMLDialogElement>(null);

  useEffect(() => {
    if (abierta) dialogo.current?.showModal();
    else dialogo.current?.close();
  }, [abierta]);

  return (
    <dialog
      ref={dialogo}
      aria-labelledby="pregunta-guardar"
      // Con Escape.
      onCancel={(evento) => {
        evento.preventDefault();
        void responder("seguir");
      }}
    >
      {abierta && <Pregunta />}
    </dialog>
  );
}

function Pregunta() {
  const { responder } = usarArchivo.getState();
  return (
    <>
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
    </>
  );
}
