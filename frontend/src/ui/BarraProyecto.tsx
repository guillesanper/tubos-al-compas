import { useEffect } from "react";
import { atenderCierre, usarArchivo } from "../estado/archivo";
import { usarNuevo } from "../estado/nuevo";
import { usarProyecto } from "../estado/proyecto";
import { usarTransporte } from "../estado/transporte";
import type { CopiaEncontrada } from "../puente/contratos";
import { Avance } from "./Avance";
import { AvisoError } from "./AvisoError";
import { NuevoProyecto } from "./NuevoProyecto";
import { PreguntaGuardar } from "./PreguntaGuardar";

const enFecha = new Intl.DateTimeFormat("es", { dateStyle: "long", timeStyle: "short" });

/** El nombre del archivo, sin su carpeta. */
const nombreDe = (ruta: string) => ruta.split(/[\\/]/).at(-1)!;

/** Nuevo, abrir y guardar, y lo que quedó de la última vez si se cerró mal. */
export function BarraProyecto() {
  const { archivo, sinGuardar, guardando, trabajo, error, errorCopia, copia } = usarArchivo();
  const { guardar, guardarComo, cancelar, conPermiso, buscarCopia } = usarArchivo.getState();
  const hayProyecto = usarProyecto((estado) => estado.proyecto !== null);
  const abriendo = usarProyecto((estado) => estado.abriendo);
  const aviso = usarProyecto((estado) => estado.aviso);
  const transportando = usarTransporte((estado) => estado.transportando);
  const { abrirProyecto } = usarProyecto.getState();
  const ocupado = guardando || abriendo;

  useEffect(() => {
    void buscarCopia();
    return atenderCierre();
  }, [buscarCopia]);
  useEffect(() => {
    window.addEventListener("keydown", alPulsar);
    return () => window.removeEventListener("keydown", alPulsar);
  }, []);

  return (
    <section className="panel" aria-label="Proyecto">
      <div className="botones">
        <button
          type="button"
          className={hayProyecto ? "secundario" : undefined}
          disabled={ocupado || transportando}
          onClick={() => conPermiso(usarNuevo.getState().abrir)}
        >
          Nuevo proyecto…
        </button>
        <button
          type="button"
          className="secundario"
          disabled={ocupado || transportando}
          onClick={() => conPermiso(abrirProyecto)}
        >
          Abrir proyecto…
        </button>
        <button
          type="button"
          className={hayProyecto ? undefined : "secundario"}
          disabled={!hayProyecto || ocupado || (archivo !== null && !sinGuardar)}
          onClick={() => void guardar()}
        >
          {archivo ? "Guardar" : "Guardar…"}
        </button>
        <button
          type="button"
          className="secundario"
          disabled={!hayProyecto || ocupado}
          onClick={() => void guardarComo()}
        >
          Guardar como…
        </button>
        {hayProyecto && (
          <span role="status" className="estado-proyecto" title={archivo?.ruta}>
            {archivo ? nombreDe(archivo.ruta) : "Proyecto nuevo"}
            {sinGuardar ? ": hay cambios sin guardar" : archivo && ": guardado"}
          </span>
        )}
      </div>
      {guardando && trabajo && (
        <Avance
          progreso={trabajo.progreso}
          mensaje={trabajo.mensaje}
          cancelar={() => void cancelar()}
        />
      )}
      {error && <AvisoError error={error} />}
      {aviso && <AvisoError error={aviso} />}
      {errorCopia && <AvisoError error={errorCopia} />}
      {copia && <Recuperacion copia={copia} ocupado={ocupado || transportando} />}
      <NuevoProyecto />
      <PreguntaGuardar />
    </section>
  );
}

function Recuperacion({ copia, ocupado }: { copia: CopiaEncontrada; ocupado: boolean }) {
  const { recuperar, descartarCopia } = usarArchivo.getState();
  return (
    <div className="recuperacion" role="status">
      <p>
        <strong>La última vez, la aplicación se cerró con cambios sin guardar.</strong>
        <br />
        Hay una copia de «{copia.titulo}», del {enFecha.format(copia.fecha * 1000)}
        {copia.ruta && `. Es de ${nombreDe(copia.ruta)}`}.
      </p>
      <div className="botones">
        <button type="button" disabled={ocupado} onClick={recuperar}>
          Recuperar
        </button>
        <button
          type="button"
          className="secundario"
          disabled={ocupado}
          onClick={() => void descartarCopia()}
        >
          Borrar la copia
        </button>
      </div>
    </div>
  );
}

/** Ctrl con S y con O. */
function alPulsar(evento: KeyboardEvent) {
  if (!evento.ctrlKey || evento.altKey) return;
  const tecla = evento.key.toLowerCase();
  if (tecla !== "s" && tecla !== "o") return;
  evento.preventDefault();
  const { pendiente, archivo, sinGuardar, guardar, guardarComo, conPermiso } =
    usarArchivo.getState();
  if (evento.repeat || pendiente || usarTransporte.getState().transportando) return;
  if (tecla === "o") conPermiso(usarProyecto.getState().abrirProyecto);
  else if (evento.shiftKey) void guardarComo();
  else if (!archivo || sinGuardar) void guardar();
}
