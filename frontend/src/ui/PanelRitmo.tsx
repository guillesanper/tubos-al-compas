import { type KeyboardEvent, useState } from "react";
import { usarProyecto } from "../estado/proyecto";
import { leerPosicion } from "../estado/reproduccion";
import { usarRitmo } from "../estado/ritmo";
import type { Deteccion, Ritmo } from "../puente/contratos";
import {
  alcance,
  COMPASES,
  mismoRitmo,
  moverCompas1,
  multiplicarTempo,
  PULSACIONES_MINIMAS,
  pulsosPorMinuto,
  TEMPO_MAXIMO,
  TEMPO_MINIMO,
} from "../ritmo/cuentas";
import { AvisoError } from "./AvisoError";
import { FormaDeOnda } from "./FormaDeOnda";
import { formatearTiempo } from "./tiempo";

/** Lo que puede desviarse el último pulso, en segundos, para dar el tempo por ajustado. */
const DESVIO_ADMISIBLE = 0.1;

const enPulsos = new Intl.NumberFormat("es", { maximumFractionDigits: 2 });

/** Decir qué tempo y qué compás lleva la canción y dónde empieza. */
export function PanelRitmo() {
  const proyecto = usarProyecto((estado) => estado.proyecto);
  const onda = usarProyecto((estado) => estado.onda);
  const escena = usarProyecto((estado) => estado.escena);
  const { preparado, metronomo, detectado, error } = usarRitmo();
  const { elegirCompas, marcarPrimero, marcarOtro, ponerMetronomo } = usarRitmo.getState();
  if (!proyecto || !onda || !escena) return null;
  const { ritmo } = proyecto.partitura;

  return (
    <section className="panel" aria-labelledby="titulo-ritmo">
      <h2 id="titulo-ritmo">Ritmo</h2>
      <FormaDeOnda key={proyecto.cancion.audio} onda={onda} escena={escena} />
      <div className="formato">
        <fieldset>
          <legend>Compás</legend>
          {COMPASES.map((tipo) => (
            <label key={`${tipo.numerador}/${tipo.denominador}`}>
              <input
                type="radio"
                name="compas"
                checked={
                  tipo.numerador === preparado.numerador &&
                  tipo.denominador === preparado.denominador
                }
                onChange={() => elegirCompas(tipo)}
              />
              {tipo.numerador}/{tipo.denominador}
            </label>
          ))}
        </fieldset>
        <Tempo ritmo={ritmo} />
      </div>
      <div className="botones">
        <button type="button" className="secundario" onClick={() => marcarPrimero(leerPosicion())}>
          El compás 1 empieza aquí
        </button>
        <button
          type="button"
          className="secundario"
          disabled={!ritmo}
          onClick={() => void marcarOtro(leerPosicion())}
        >
          Aquí empieza otro compás
        </button>
      </div>
      <p role="status">{explicar(ritmo, escena.duracion, proyecto.deteccion, detectado)}</p>
      {ritmo && <Correcciones ritmo={ritmo} duracion={escena.duracion} detectado={detectado} />}
      {error && <AvisoError error={error} />}
      <label className="casilla">
        <input
          type="checkbox"
          checked={metronomo}
          disabled={!ritmo}
          onChange={(evento) => ponerMetronomo(evento.target.checked)}
        />
        Metrónomo sobre la canción. No sale en el vídeo.
      </label>
    </section>
  );
}

interface DatosCorrecciones {
  ritmo: Ritmo;
  duracion: number;
  detectado: Ritmo | null;
}

/** Lo que más se equivoca la detección, para arreglarlo sin marcar el ritmo a mano. */
function Correcciones({ ritmo, duracion, detectado }: DatosCorrecciones) {
  const { corregir } = usarRitmo.getState();
  const botones: [string, Ritmo | null][] = [
    ["Mitad de tempo", multiplicarTempo(ritmo, 0.5)],
    ["Doble de tempo", multiplicarTempo(ritmo, 2)],
    ["Compás 1 un pulso antes", moverCompas1(ritmo, -1, duracion)],
    ["Compás 1 un pulso después", moverCompas1(ritmo, 1, duracion)],
  ];
  if (detectado && !mismoRitmo(ritmo, detectado)) {
    botones.push(["Volver al ritmo detectado", detectado]);
  }
  return (
    <div className="botones">
      {botones.map(([nombre, corregido]) => (
        <button
          key={nombre}
          type="button"
          className="secundario"
          disabled={!corregido}
          onClick={() => corregido && corregir(corregido)}
        >
          {nombre}
        </button>
      ))}
    </div>
  );
}

/** Qué falta por hacer. */
function explicar(
  ritmo: Ritmo | null,
  duracion: number,
  deteccion: Deteccion | null,
  detectado: Ritmo | null,
): string {
  if (ritmo && detectado && mismoRitmo(ritmo, detectado)) {
    return "Ritmo detectado. Pon el metrónomo y escucha si encaja, también al final. Si va el doble de rápido o de lento, o el compás empieza en otro pulso, corrígelo con los botones.";
  }
  if (!ritmo && deteccion === "variable") {
    return "El tempo de esta canción parece cambiar, y hace falta uno fijo. Puedes marcarlo con «Marcar el ritmo», pero comprueba con el metrónomo que no se separa.";
  }
  if (!ritmo && deteccion === "sin_pulso") {
    return "No se ha encontrado un ritmo claro. Reproduce la canción y pulsa «Marcar el ritmo» con cada pulso, o escribe el tempo si lo sabes.";
  }
  if (!ritmo) {
    return "Reproduce la canción y pulsa «Marcar el ritmo» con cada pulso, o escribe el tempo si lo sabes.";
  }
  if (ritmo.margen * (duracion - ritmo.compas_1) <= DESVIO_ADMISIBLE) {
    return "Tempo ajustado. Pon el metrónomo y escucha si encaja también al final.";
  }
  const limite = alcance(ritmo);
  const donde =
    limite < duracion
      ? `como mucho en ${formatearTiempo(limite)}. Después, repítelo con uno más lejano`
      : "lo más cerca del final que puedas";
  return `Tempo aproximado. Marca dónde empieza el compás 1 y, después, el principio de otro compás, ${donde}.`;
}

function Tempo({ ritmo }: { ritmo: Ritmo | null }) {
  const pulsaciones = usarRitmo((estado) => estado.pulsaciones.length);
  const { escribirTempo, pulsar } = usarRitmo.getState();
  // Nulo si no se está escribiendo: se ve entonces el tempo que hay.
  const [escrito, ponerEscrito] = useState<string | null>(null);
  const [malo, ponerMalo] = useState(false);
  const actual = ritmo ? enPulsos.format(pulsosPorMinuto(ritmo)) : "";

  const aceptar = () => {
    // Sin cambios no se toca: el tempo tiene más decimales de los que se ven.
    const cambia = escrito !== null && escrito.trim() !== "" && escrito.trim() !== actual;
    ponerMalo(cambia && !escribirTempo(escrito));
    ponerEscrito(null);
  };
  const alTeclear = (evento: KeyboardEvent) => {
    if (evento.repeat || (evento.key !== " " && evento.key !== "Enter")) return;
    evento.preventDefault();
    pulsar(evento.timeStamp);
  };

  return (
    <div className="tempo">
      <label className="campo">
        <span>Pulsos por minuto</span>
        <input
          type="text"
          inputMode="decimal"
          value={escrito ?? actual}
          onChange={(evento) => ponerEscrito(evento.target.value)}
          onBlur={aceptar}
          onKeyDown={(evento) => evento.key === "Enter" && aceptar()}
        />
      </label>
      {/* Al apretar, no al soltar: es cuando se marca el pulso. */}
      <button
        type="button"
        onPointerDown={(evento) => evento.button === 0 && pulsar(evento.timeStamp)}
        onKeyDown={alTeclear}
      >
        Marcar el ritmo
      </button>
      <span role="status">
        {malo
          ? `Escribe un número entre ${TEMPO_MINIMO} y ${TEMPO_MAXIMO}.`
          : pulsaciones > 0 && pulsaciones < PULSACIONES_MINIMAS && "Sigue marcando…"}
      </span>
    </div>
  );
}
