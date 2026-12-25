import { usarGuardado } from "../estado/guardado";
import { Avance } from "./Avance";
import { AvisoError } from "./AvisoError";

const enMegas = new Intl.NumberFormat("es", { maximumFractionDigits: 1 });

/** Guardar en un archivo el audio transportado. */
export function GuardarAudio() {
  const { ocupado, trabajo, guardado, error, guardar, cancelar } = usarGuardado();

  return (
    <>
      {error && <AvisoError error={error} />}
      {!ocupado && trabajo?.estado === "cancelado" && (
        <p role="status">Guardado cancelado. No se ha creado ningún archivo.</p>
      )}
      {guardado && (
        <p role="status" className="guardado">
          <strong>Audio guardado</strong> ({enMegas.format(guardado.tamano / 1e6)} MB)
          <br />
          {guardado.ruta}
        </p>
      )}
      {ocupado && trabajo ? (
        <Avance
          progreso={trabajo.progreso}
          mensaje={trabajo.mensaje}
          cancelar={() => void cancelar()}
        />
      ) : (
        <button type="button" disabled={ocupado} onClick={() => void guardar()}>
          Guardar el audio transportado…
        </button>
      )}
    </>
  );
}
