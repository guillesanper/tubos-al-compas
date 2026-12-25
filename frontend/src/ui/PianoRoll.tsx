import {
  type KeyboardEvent,
  type PointerEvent,
  useEffect,
  useEffectEvent,
  useRef,
  useState,
} from "react";
import { usarEnsayo } from "../estado/ensayo";
import { tocar } from "../estado/escucha";
import { usarGrabacion } from "../estado/grabacion";
import { usarMidi } from "../estado/midi";
import { usarNotas } from "../estado/notas";
import { usarProyecto } from "../estado/proyecto";
import { leerPosicion, usarReproduccion } from "../estado/reproduccion";
import { dibujarPianoRoll } from "../piano-roll/dibujar";
import { type Edicion, final, type Notas } from "../piano-roll/edicion";
import {
  acotarArriba,
  ANCHO_TECLADO,
  enT,
  filasVisibles,
  mirar,
  type Plano,
  type Punto,
  type Trozo,
} from "../piano-roll/geometria";
import { alturaDe, continuar, empezar, type Gesto } from "../piano-roll/gestos";
import { nombrar } from "../piano-roll/nombres";
import { letrasDesde } from "../piano-roll/teclas";
import type { Escena, Ritmo } from "../puente/contratos";
import { aSegundos, aTicks, ticksPorCompas, ticksPorPulso } from "../ritmo/cuentas";
import { ampliar, ANCHO_MINIMO, type DatosOnda, encajar, seguir, type Vista } from "../ritmo/onda";
import { Grabando } from "./Grabando";
import { usarCursor } from "./usarCursor";
import { usarTamano } from "./usarTamano";
import { usarTeclasDePiano } from "./usarTeclasDePiano";

/** Segundos que se ven al abrir una canción. */
const ANCHO_INICIAL = 10;
/** Los tubos, de Do4 a Do5, quedan centrados. */
const ARRIBA_INICIAL = 76;

const SIN_LETRAS: ReadonlyMap<number, string> = new Map();

interface Propiedades {
  ritmo: Ritmo;
  notas: Notas;
  onda: DatosOnda;
  escena: Escena;
}

export function PianoRoll({ ritmo, notas, onda, escena }: Propiedades) {
  const { duracion, tubos } = escena;
  const semitonos = usarProyecto((estado) => estado.semitonos);
  const seleccion = usarNotas((estado) => estado.seleccion);
  const rejilla = usarNotas((estado) => estado.rejilla);
  const celda = usarNotas((estado) => estado.celda);
  const trozoPuesto = usarEnsayo((estado) => estado.trozo);
  const { grabando, toma, base, tocadas } = usarGrabacion();
  const sonando = usarReproduccion((estado) => estado.marcha === "en_marcha");
  const [vista, ponerVista] = useState<Vista>(() =>
    encajar({ desde: 0, ancho: ANCHO_INICIAL }, duracion),
  );
  const [filaDeArriba, ponerArriba] = useState(ARRIBA_INICIAL);
  const [gesto, ponerGesto] = useState<Gesto | null>(null);
  const [conFoco, ponerConFoco] = useState(false);
  const refMarco = useRef<HTMLDivElement>(null);
  const refLienzo = useRef<HTMLCanvasElement>(null);
  const refCursor = useRef<HTMLDivElement>(null);
  usarTeclasDePiano(refMarco);
  const tamano = usarTamano(refLienzo);

  const alto = tamano.alto / tamano.escala;
  const arriba = acotarArriba(filaDeArriba, alto);
  const plano: Plano = {
    ancho: tamano.ancho / tamano.escala,
    alto,
    vista,
    arriba,
    ritmo,
    semitonos,
    duracion,
  };
  // Lo que se está arrastrando se ve antes de guardarlo.
  const visible: Edicion = gesto?.edicion ?? { notas, seleccion };
  const trozo = (gesto?.tipo === "repetir" && gesto.trozo) || trozoPuesto;
  const teclas = gesto?.tipo === "tocar" ? new Set([gesto.midi]) : tocadas;
  const letras = conFoco || grabando ? letrasDesde(base) : SIN_LETRAS;
  const rectangulo = gesto?.tipo === "elegir" ? gesto.rectangulo : null;

  // Como en la forma de onda, el cursor va aparte: en marcha no hay que redibujar las notas.
  useEffect(() => {
    if (!tamano.ancho) return;
    const lienzo = refLienzo.current!;
    if (lienzo.width !== tamano.ancho) lienzo.width = tamano.ancho;
    if (lienzo.height !== tamano.alto) lienzo.height = tamano.alto;
    dibujarPianoRoll(
      lienzo.getContext("2d")!,
      plano,
      {
        // Lo que se graba se ve donde ha caído. Al terminar se ajusta.
        notas: toma.length ? [...visible.notas, ...toma] : visible.notas,
        seleccion: visible.seleccion,
        tubos,
        onda,
        rejilla,
        celda: conFoco && !grabando ? celda : null,
        trozo,
        teclas,
        letras,
        rectangulo,
      },
      tamano.escala,
    );
  });

  usarCursor(vista, ponerVista, duracion, (t, { desde, ancho }) => {
    const parte = (t - desde) / ancho;
    const cursor = refCursor.current!;
    cursor.hidden = parte < 0 || parte > 1;
    cursor.style.left = `calc(${ANCHO_TECLADO}px + ${parte} * (100% - ${ANCHO_TECLADO}px))`;
  });

  const cambiarAncho = (factor: number, t = Math.max(0, leerPosicion())) =>
    ponerVista(ampliar(vista, factor, t, duracion));

  const alRodar = useEffectEvent((evento: WheelEvent) => {
    const { deltaX, deltaY, shiftKey, ctrlKey } = evento;
    if (ctrlKey) {
      evento.preventDefault();
      cambiarAncho(2 ** (-deltaY / 300), enT(plano, puntoDe(evento)[0]));
    } else if (shiftKey || Math.abs(deltaX) > Math.abs(deltaY)) {
      evento.preventDefault();
      const parte = (deltaX || deltaY) / plano.ancho;
      ponerVista(encajar({ ...vista, desde: vista.desde + parte * vista.ancho }, duracion));
    } else {
      const otra = acotarArriba(arriba - Math.sign(deltaY) * 2, alto);
      // En los extremos del teclado sigue moviéndose la página.
      if (otra === arriba) return;
      evento.preventDefault();
      ponerArriba(otra);
    }
  });
  // React escucha la rueda sin dejar que se anule el desplazamiento de la página.
  useEffect(() => {
    const marco = refMarco.current!;
    marco.addEventListener("wheel", alRodar, { passive: false });
    return () => marco.removeEventListener("wheel", alRodar);
  }, []);

  const puntoDe = ({ clientX, clientY }: { clientX: number; clientY: number }): Punto => {
    const { left, top } = refMarco.current!.getBoundingClientRect();
    return [clientX - left, clientY - top];
  };

  const alApretar = (evento: PointerEvent<HTMLDivElement>) => {
    if (evento.button !== 0 || !evento.isPrimary) return;
    evento.currentTarget.setPointerCapture(evento.pointerId);
    const punto = puntoDe(evento);
    const lugar = mirar(plano, notas, ...punto);
    if (lugar.zona === "regla" || lugar.zona === "vacio") {
      const tick = Math.floor(aTicks(ritmo, lugar.t) / rejilla + 1e-6) * rejilla;
      const { midi } = lugar.zona === "vacio" ? lugar : celda;
      usarNotas.getState().ponerCelda({ tick, midi });
    }
    const varias = evento.shiftKey || evento.ctrlKey;
    const nuevo = empezar(plano, { notas, seleccion }, rejilla, punto, varias);
    const altura = nuevo && alturaDe(nuevo, plano);
    if (altura !== null) tocar(altura);
    ponerGesto(nuevo);
  };
  const alMover = (evento: PointerEvent<HTMLDivElement>) => {
    const punto = puntoDe(evento);
    if (!gesto) {
      evento.currentTarget.style.cursor = elegirPuntero(plano, notas, punto);
      return;
    }
    const siguiente = continuar(gesto, plano, punto);
    const altura = alturaDe(siguiente, plano);
    if (altura !== null && altura !== alturaDe(gesto, plano)) tocar(altura);
    ponerGesto(siguiente);
  };
  const alSoltar = (evento: PointerEvent<HTMLDivElement>) => {
    if (!gesto) return;
    const final = continuar(gesto, plano, puntoDe(evento));
    ponerGesto(null);
    if (final.tipo !== "repetir") usarNotas.getState().aplicar(final.alSoltar);
    else if (final.trozo) usarEnsayo.getState().ponerTrozo(final.trozo);
    else if (!final.arrastrando) usarReproduccion.getState().buscar(enT(plano, final.punto[0]));
  };
  const borrarEn = (evento: { clientX: number; clientY: number; preventDefault: () => void }) => {
    evento.preventDefault();
    const lugar = mirar(plano, notas, ...puntoDe(evento));
    if (lugar.zona !== "nota" || gesto) return;
    usarNotas.getState().elegir([lugar.nota]);
    usarNotas.getState().borrar();
  };

  /** Mueve lo que se ve para que quepan el tick y la nota. */
  const ensenar = (tick: number, midi: number) => {
    ponerVista(seguir(vista, Math.max(0, aSegundos(ritmo, tick)), duracion));
    const filas = filasVisibles(alto);
    if (midi > arriba) ponerArriba(midi);
    else if (midi <= arriba - filas) ponerArriba(midi + filas - 1);
  };

  const importado = usarMidi((estado) => estado.importado);
  const ensenarImportado = useEffectEvent(() => {
    const elegidas = [...seleccion];
    const alturas = elegidas.map(({ midi }) => midi + semitonos);
    if (!elegidas.length) return;
    ponerVista(encajar({ ...vista, desde: aSegundos(ritmo, elegidas[0]!.tick) - 0.5 }, duracion));
    const centro = (Math.min(...alturas) + Math.max(...alturas)) / 2;
    ponerArriba(acotarArriba(Math.round(centro + filasVisibles(alto) / 2), alto));
  });
  useEffect(() => {
    if (importado) ensenarImportado();
  }, [importado]);

  const alTeclear = (evento: KeyboardEvent) => {
    // Escape abandona lo que se está arrastrando. Las demás teclas esperan.
    if (gesto) return evento.key === "Escape" ? ponerGesto(null) : undefined;
    const accion = buscarAccion(evento, { notas, semitonos, cambiarAncho });
    if (!accion) return;
    evento.preventDefault();
    accion();
    const ahora = usarNotas.getState();
    if (!evento.key.startsWith("Arrow") && !["Enter", "Home", "End"].includes(evento.key)) return;
    const [primera] = ahora.seleccion;
    const { tick, midi } = primera
      ? { ...primera, midi: primera.midi + semitonos }
      : ahora.celda;
    ensenar(tick, midi);
    if (["ArrowUp", "ArrowDown", "Enter"].includes(evento.key)) tocar(midi);
  };

  return (
    <>
      <div
        ref={refMarco}
        className="piano-roll"
        role="application"
        tabIndex={0}
        aria-label="Piano roll"
        aria-describedby="donde-se-escribe"
        onFocus={() => {
          ponerConFoco(true);
          usarGrabacion.getState().preparar();
        }}
        onBlur={() => ponerConFoco(false)}
        onKeyDown={alTeclear}
        onPointerDown={alApretar}
        onPointerMove={alMover}
        onPointerUp={alSoltar}
        onPointerCancel={() => ponerGesto(null)}
        onContextMenu={borrarEn}
      >
        <canvas ref={refLienzo} />
        <div ref={refCursor} className="cursor" />
      </div>
      {vista.ancho < duracion && (
        <input
          type="range"
          aria-label="Trozo del piano roll que se ve"
          min={0}
          max={duracion - vista.ancho}
          step="any"
          value={vista.desde}
          onChange={(evento) =>
            ponerVista(encajar({ ...vista, desde: evento.target.valueAsNumber }, duracion))
          }
        />
      )}
      <div className="herramientas">
        <button
          type="button"
          aria-label={sonando ? "Pausar en el piano roll" : "Reproducir en el piano roll"}
          onClick={alternarMarcha}
        >
          {sonando ? "Pausar" : "Reproducir"}
        </button>
        <button
          type="button"
          className={grabando ? "grabando" : "secundario"}
          onClick={() => {
            const { grabar, terminar } = usarGrabacion.getState();
            if (grabando) return terminar();
            grabar();
            refMarco.current!.focus({ preventScroll: true });
          }}
        >
          {grabando ? "Terminar de grabar" : "Grabar tocando"}
        </button>
        <button
          type="button"
          className="secundario"
          aria-label="Acercar el piano roll"
          disabled={vista.ancho <= Math.min(ANCHO_MINIMO, duracion)}
          onClick={() => cambiarAncho(2)}
        >
          Acercar
        </button>
        <button
          type="button"
          className="secundario"
          aria-label="Alejar el piano roll"
          disabled={vista.ancho >= duracion}
          onClick={() => cambiarAncho(0.5)}
        >
          Alejar
        </button>
        <button
          type="button"
          className="secundario"
          aria-pressed={trozoPuesto !== null}
          onClick={() => usarEnsayo.getState().alternarTrozo()}
        >
          {trozoPuesto ? "Dejar de repetir" : "Repetir un trozo"}
        </button>
        <span id="donde-se-escribe" role="status">
          {seleccion.size > 0
            ? `${seleccion.size} ${seleccion.size === 1 ? "nota elegida" : "notas elegidas"}`
            : `Recuadro en ${describirCelda(ritmo, celda.tick)}, ${nombrar(celda.midi)}`}
        </span>
      </div>
      {grabando && <Grabando ritmo={ritmo} />}
      {trozoPuesto && <p role="status">{describirTrozo(ritmo, trozoPuesto)}</p>}
    </>
  );
}

function describirTrozo(ritmo: Ritmo, { inicio, fin }: Trozo): string {
  return `Se repite desde ${describirCelda(ritmo, inicio)}, hasta ${describirCelda(ritmo, fin)}.`;
}

function alternarMarcha() {
  const { marcha, reproducir, pausar } = usarReproduccion.getState();
  if (marcha === "en_marcha") pausar();
  else reproducir();
}

function describirCelda(ritmo: Ritmo, tick: number): string {
  const largo = ticksPorCompas(ritmo);
  const compas = Math.floor(tick / largo);
  const pulso = Math.floor((tick - compas * largo) / ticksPorPulso(ritmo)) + 1;
  return compas < 0 ? `el pulso ${pulso}, antes del compás 1` : `el compás ${compas + 1}, pulso ${pulso}`;
}

function elegirPuntero(plano: Plano, notas: Notas, [x, y]: Punto): string {
  const lugar = mirar(plano, notas, x, y);
  if (lugar.zona === "nota") return lugar.borde ? "ew-resize" : "grab";
  return lugar.zona === "vacio" ? "crosshair" : "default";
}

interface Contexto {
  notas: Notas;
  semitonos: number;
  cambiarAncho: (factor: number) => void;
}

/** Qué hace una tecla, o nada si no es de aquí. */
function buscarAccion(
  { key, shiftKey, ctrlKey, metaKey, altKey }: KeyboardEvent,
  { notas, semitonos, cambiarAncho }: Contexto,
): (() => void) | undefined {
  const estado = usarNotas.getState();
  const { celda, rejilla, seleccion } = estado;
  if (altKey) return undefined;
  const vertical = { ArrowUp: 1, ArrowDown: -1 }[key];
  const horizontal = { ArrowRight: 1, ArrowLeft: -1 }[key];
  if (vertical) {
    if (seleccion.size) {
      return () => (ctrlKey ? estado.cambiarOctava(vertical) : estado.mover(0, vertical));
    }
    const salto = vertical * (ctrlKey ? 12 : 1);
    return () => estado.ponerCelda({ ...celda, midi: celda.midi + salto });
  }
  if (horizontal) {
    if (seleccion.size) {
      return () => (shiftKey ? estado.alargar(horizontal) : estado.mover(horizontal, 0));
    }
    return () => estado.moverCelda(horizontal);
  }
  if (ctrlKey || metaKey) {
    const conControl: Record<string, () => void> = {
      z: shiftKey ? estado.rehacer : estado.deshacer,
      y: estado.rehacer,
      c: estado.copiar,
      v: estado.pegar,
      d: estado.duplicar,
      a: estado.elegirTodo,
    };
    return conControl[key.toLowerCase()];
  }
  const sueltas: Record<string, () => void> = {
    " ": alternarMarcha,
    Enter: () => {
      const hay = notas.findLast(
        ({ tick, duracion, midi }) =>
          midi + semitonos === celda.midi && celda.tick >= tick && celda.tick < tick + duracion,
      );
      if (hay) estado.elegir([hay]);
      else estado.escribir(celda.tick, celda.midi);
    },
    Escape: () => estado.elegir([]),
    r: usarEnsayo.getState().alternarTrozo,
    R: usarEnsayo.getState().extenderTrozo,
    Delete: estado.borrar,
    Backspace: estado.borrar,
    Home: () => estado.ponerCelda({ ...celda, tick: 0 }),
    End: () => {
      if (notas.length) {
        const tick = Math.ceil(final(notas) / rejilla) * rejilla;
        estado.ponerCelda({ ...celda, tick });
      }
    },
    "+": () => cambiarAncho(2),
    "-": () => cambiarAncho(0.5),
  };
  return sueltas[key];
}
