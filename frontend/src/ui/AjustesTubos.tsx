import { usarProyecto } from "../estado/proyecto";
import { tubosQueSeUsan } from "../estado/tonos";
import {
  conOctava,
  conSostenidos,
  LOS_OCHO,
  mismosTubos,
  TODOS_LOS_TUBOS,
} from "../estado/tubos";
import { nombrar } from "../piano-roll/nombres";
import type { Tubo } from "../puente/contratos";

/** Lo que cabe dentro de un bloque. */
const LETRAS = 5;

/** Qué tubos hay, y el nombre y el color de cada uno. */
export function AjustesTubos({ tubos }: { tubos: readonly Tubo[] }) {
  const { cambiarTubo, restaurarTubos } = usarProyecto.getState();

  return (
    <section className="panel">
      <h2>Tubos</h2>
      <QueTubos />
      <ul className="tubos">
        {tubos.map(({ midi, nombre, color }, i) => (
          <li key={midi}>
            <input
              type="color"
              aria-label={`Color del tubo ${i + 1}`}
              value={color}
              onChange={(evento) => cambiarTubo(midi, { color: evento.target.value })}
            />
            <input
              type="text"
              aria-label={`Nombre del tubo ${i + 1}`}
              maxLength={LETRAS}
              value={nombre}
              onChange={(evento) => cambiarTubo(midi, { nombre: evento.target.value })}
            />
          </li>
        ))}
      </ul>
      <button type="button" className="secundario" onClick={restaurarTubos}>
        Restaurar nombres y colores
      </button>
    </section>
  );
}

const SIN_NOTAS: never[] = [];

function QueTubos() {
  const tubos = usarProyecto((estado) => estado.tubos);
  const semitonos = usarProyecto((estado) => estado.semitonos);
  const notas = usarProyecto((estado) => estado.proyecto?.partitura.notas ?? SIN_NOTAS);
  const { ponerTubos } = usarProyecto.getState();
  const grupos = [
    ["Añadir sostenidos", conSostenidos(tubos)],
    ["Añadir octava grave", conOctava(tubos, "grave")],
    ["Añadir octava aguda", conOctava(tubos, "aguda")],
    ["Quitar los que no se usan", tubosQueSeUsan(notas, tubos, semitonos)],
    ["Dejar los ocho de partida", LOS_OCHO],
  ] as const;

  return (
    <>
      <p role="status">
        {tubos.length === 1 ? "Hay 1 tubo." : `Hay ${tubos.length} tubos.`} Cuantos menos, más anchos
        salen.
      </p>
      <div className="grupos">
        {grupos.map(([nombre, elegidos]) => (
          <button
            key={nombre}
            type="button"
            className="secundario"
            disabled={!elegidos.length || mismosTubos(elegidos, tubos)}
            onClick={() => ponerTubos(elegidos)}
          >
            {nombre}
          </button>
        ))}
      </div>
      <details className="ayuda">
        <summary>Elegir tubo a tubo</summary>
        <ul className="cuales">
          {TODOS_LOS_TUBOS.map((midi) => {
            const esta = tubos.includes(midi);
            return (
              <li key={midi}>
                <button
                  type="button"
                  className="secundario"
                  aria-label={`Tubo de ${nombrar(midi)}`}
                  aria-pressed={esta}
                  disabled={esta && tubos.length === 1}
                  onClick={() =>
                    ponerTubos(esta ? tubos.filter((otro) => otro !== midi) : [...tubos, midi])
                  }
                >
                  {nombrar(midi)}
                </button>
              </li>
            );
          })}
        </ul>
      </details>
    </>
  );
}
