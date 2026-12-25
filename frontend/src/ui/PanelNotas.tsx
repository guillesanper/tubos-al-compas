import { ESCUCHAS, usarEscucha } from "../estado/escucha";
import { avisarSinTubo, REJILLAS, usarNotas, usarSinTubo } from "../estado/notas";
import { usarProyecto } from "../estado/proyecto";
import { PianoRoll } from "./PianoRoll";

/** Escribir la melodía sobre la canción. */
export function PanelNotas() {
  const proyecto = usarProyecto((estado) => estado.proyecto);
  const onda = usarProyecto((estado) => estado.onda);
  const escena = usarProyecto((estado) => estado.escena);
  const sinTubo = usarSinTubo();
  if (!proyecto || !onda || !escena) return null;
  const { ritmo, notas } = proyecto.partitura;

  return (
    <section className="panel" aria-labelledby="titulo-notas">
      <h2 id="titulo-notas">Notas</h2>
      {ritmo ? (
        <>
          <Herramientas />
          <PianoRoll
            key={proyecto.cancion.audio}
            ritmo={ritmo}
            notas={notas}
            onda={onda}
            escena={escena}
          />
          <QueSeOye />
          <p role="status">
            {notas.length === 0
              ? "Todavía no hay notas. Haz clic en la cuadrícula para poner la primera."
              : `${notas.length} ${notas.length === 1 ? "nota" : "notas"}.`}
          </p>
          {sinTubo > 0 && <p className="atencion">{avisarSinTubo(sinTubo)}</p>}
          <Ayuda />
        </>
      ) : (
        <p>Marca antes el ritmo: las notas se colocan en sus pulsos.</p>
      )}
    </section>
  );
}

function Herramientas() {
  const estado = usarNotas();
  const nada = estado.seleccion.size === 0;
  const botones = [
    ["Deshacer", estado.deshacer, estado.pasado.length === 0],
    ["Rehacer", estado.rehacer, estado.futuro.length === 0],
    ["Copiar", estado.copiar, nada],
    ["Pegar", estado.pegar, estado.portapapeles.length === 0],
    ["Duplicar", estado.duplicar, nada],
    ["Borrar", estado.borrar, nada],
  ] as const;

  return (
    <div className="herramientas">
      <label>
        Ajustar a
        <select
          value={estado.rejilla}
          onChange={(evento) => estado.ponerRejilla(Number(evento.target.value))}
        >
          {REJILLAS.map(({ ticks, nombre }) => (
            <option key={ticks} value={ticks}>
              {nombre}
            </option>
          ))}
        </select>
      </label>
      {botones.map(([nombre, accion, apagado]) => (
        <button
          key={nombre}
          type="button"
          className="secundario"
          disabled={apagado}
          onClick={accion}
        >
          {nombre}
        </button>
      ))}
    </div>
  );
}

function QueSeOye() {
  const { oir, elegir } = usarEscucha();
  return (
    <div className="formato">
      <fieldset>
        <legend>Al reproducir se oye</legend>
        {ESCUCHAS.map((opcion) => (
          <label key={opcion.oir}>
            <input
              type="radio"
              name="oir"
              checked={oir === opcion.oir}
              onChange={() => elegir(opcion.oir)}
            />
            {opcion.nombre}
          </label>
        ))}
      </fieldset>
      <p className="ayuda">El vídeo lleva siempre la canción, sin el sonido de las notas.</p>
    </div>
  );
}

function Ayuda() {
  return (
    <details className="ayuda">
      <summary>Cómo se usa, con el ratón y con el teclado</summary>
      <ul>
        <li>Clic en un hueco: pone una nota. Si arrastras, la alargas.</li>
        <li>Arrastrar una nota la mueve, y arrastrar su final la alarga o la acorta.</li>
        <li>Clic derecho en una nota: la borra.</li>
        <li>Mayúsculas y arrastrar: elige varias. Mayúsculas y clic: añade o quita una.</li>
        <li>Clic arriba, en los números: lleva la canción a ese punto.</li>
        <li>
          Rueda del ratón: sube y baja. Con Mayúsculas avanza y retrocede, y con Ctrl acerca y aleja.
        </li>
        <li>
          Flechas: mueven el recuadro o, si hay notas elegidas, las notas. Con Ctrl, arriba y abajo
          cambian de octava.
        </li>
        <li>Intro: pone una nota en el recuadro o elige la que hay. Escape: deja de elegir.</li>
        <li>Mayúsculas y flecha izquierda o derecha: acorta o alarga las notas elegidas.</li>
        <li>Espacio: reproduce y pausa. Más y menos: acercan y alejan. Supr: borra.</li>
        <li>Ctrl con Z, Y, C, V, D y A: deshacer, rehacer, copiar, pegar, duplicar y elegir todo.</li>
      </ul>
    </details>
  );
}
