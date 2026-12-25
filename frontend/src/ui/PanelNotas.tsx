import { usarEnsayo, VELOCIDADES } from "../estado/ensayo";
import { ESCUCHAS, usarEscucha } from "../estado/escucha";
import { REJILLAS, usarNotas } from "../estado/notas";
import { usarProyecto } from "../estado/proyecto";
import { Avance } from "./Avance";
import { AvisoError } from "./AvisoError";
import { AyudaGrabar } from "./AyudaGrabar";
import { contarNotas } from "./cambiosMidi";
import { IntercambioMidi } from "./IntercambioMidi";
import { NotasYTubos } from "./NotasYTubos";
import { PianoRoll } from "./PianoRoll";

/** Escribir la melodía sobre la canción. */
export function PanelNotas() {
  const proyecto = usarProyecto((estado) => estado.proyecto);
  const onda = usarProyecto((estado) => estado.onda);
  const escena = usarProyecto((estado) => estado.escena);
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
          <div className="formato">
            <QueSeOye />
            <Velocidad />
          </div>
          <PreparandoLenta />
          <Volumenes />
          <p>El vídeo lleva siempre la canción a su velocidad, sin el sonido de las notas.</p>
          <p role="status">
            {notas.length === 0
              ? "Todavía no hay notas. Haz clic en la cuadrícula para poner la primera."
              : `${contarNotas(notas.length)}.`}
          </p>
          {notas.length > 0 && <NotasYTubos notas={notas} />}
          <IntercambioMidi notas={notas} ritmo={ritmo} />
          <AyudaGrabar />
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
    ["Bajar una octava", () => estado.cambiarOctava(-1), nada],
    ["Subir una octava", () => estado.cambiarOctava(1), nada],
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

const enPorcentaje = new Intl.NumberFormat("es", { style: "percent" });
const VOLUMENES = [
  { de: "cancion", nombre: "Volumen de la canción" },
  { de: "notas", nombre: "Volumen de las notas" },
] as const;

function QueSeOye() {
  const { oir, elegir } = usarEscucha();
  return (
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
  );
}

function Velocidad() {
  const { velocidad, elegirVelocidad } = usarEnsayo();
  return (
    <fieldset>
      <legend>Velocidad</legend>
      {VELOCIDADES.map((opcion) => (
        <label key={opcion}>
          <input
            type="radio"
            name="velocidad"
            checked={velocidad === opcion}
            onChange={() => elegirVelocidad(opcion)}
          />
          {opcion} %
        </label>
      ))}
    </fieldset>
  );
}

function PreparandoLenta() {
  const { preparando, trabajo, error, elegirVelocidad } = usarEnsayo();
  return (
    <>
      {preparando && (
        <Avance
          progreso={trabajo?.progreso ?? 0}
          mensaje={trabajo?.mensaje ?? "En espera"}
          cancelar={() => elegirVelocidad(100)}
        />
      )}
      {error && <AvisoError error={error} />}
    </>
  );
}

function Volumenes() {
  const { volumenes, ponerVolumen } = usarEscucha();
  return (
    <div className="formato">
      {VOLUMENES.map(({ de, nombre }) => (
        <label key={de} className="ajuste">
          <span>{nombre}</span>
          <output>{enPorcentaje.format(volumenes[de])}</output>
          <input
            type="range"
            aria-label={nombre}
            min={0}
            max={1}
            step={0.05}
            value={volumenes[de]}
            aria-valuetext={enPorcentaje.format(volumenes[de])}
            onChange={(evento) => ponerVolumen(de, evento.target.valueAsNumber)}
          />
        </label>
      ))}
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
        <li>Clic arriba, en los números: lleva la canción a ese punto. Arrastrar ahí: repite ese trozo.</li>
        <li>Clic en el piano de la izquierda: suena esa nota. También se puede arrastrar.</li>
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
        <li>
          R: repite el compás del recuadro o las notas elegidas, y deja de repetir. Mayúsculas y R:
          alarga lo que se repite hasta el compás del recuadro.
        </li>
        <li>Ctrl con Z, Y, C, V, D y A: deshacer, rehacer, copiar, pegar, duplicar y elegir todo.</li>
      </ul>
    </details>
  );
}
