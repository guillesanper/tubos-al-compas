import { usarReproduccion } from "../estado/reproduccion";
import type { Tubo } from "../puente/contratos";

/** Lo que cabe dentro de un bloque. */
const LETRAS = 5;

export function AjustesTubos({ tubos }: { tubos: readonly Tubo[] }) {
  const cambiarTubo = usarReproduccion((estado) => estado.cambiarTubo);
  const restaurarTubos = usarReproduccion((estado) => estado.restaurarTubos);

  return (
    <section className="panel">
      <h2>Tubos</h2>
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
        Restaurar
      </button>
    </section>
  );
}
