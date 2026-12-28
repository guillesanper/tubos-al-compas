import { usarProyecto } from "../estado/proyecto";
import { Avance } from "./Avance";

/** Lo que falta para que se abra la canción o el proyecto. */
export function AvancePreparacion() {
  const trabajo = usarProyecto((estado) => estado.trabajo);
  const { cancelar } = usarProyecto.getState();
  if (!trabajo) return null;
  // Cuando el trabajo ya ha terminado queda abrir el audio, y eso no se puede cancelar.
  const preparada = trabajo.estado === "completado";
  return (
    <Avance
      progreso={trabajo.progreso}
      mensaje={preparada ? "Abriendo la canción" : trabajo.mensaje || "Preparando la canción"}
      cancelar={preparada ? undefined : () => void cancelar()}
    />
  );
}
