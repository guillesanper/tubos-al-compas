import { useMemo } from "react";
import { avisarSinTubo, usarNotas, usarSinTubo } from "../estado/notas";
import { usarProyecto } from "../estado/proyecto";
import { conSigno, enSemitonos } from "../estado/semitonos";
import { mejorTono, probarTonos, tubosQueFaltan } from "../estado/tonos";
import { usarTransporte } from "../estado/transporte";
import type { Notas } from "../piano-roll/edicion";
import { Avance } from "./Avance";
import { AvisoError } from "./AvisoError";

/** Qué notas no tienen tubo y cómo arreglarlo: otro tono, otra octava o más tubos. */
export function NotasYTubos({ notas }: { notas: Notas }) {
  const tubos = usarProyecto((estado) => estado.tubos);
  const semitonos = usarProyecto((estado) => estado.semitonos);
  const abriendo = usarProyecto((estado) => estado.abriendo);
  const { transportando, trabajo, error } = usarTransporte();
  const { cambiarA, cancelar } = usarTransporte.getState();
  const { ponerTubos } = usarProyecto.getState();
  const sinTubo = usarSinTubo();
  const tonos = useMemo(() => probarTonos(notas, tubos), [notas, tubos]);
  const mejor = mejorTono(tonos);
  const mejora = mejor.caben > notas.length - sinTubo;
  const faltan = tubosQueFaltan(notas, tubos, semitonos);
  const ocupado = transportando || abriendo;

  return (
    <>
      {sinTubo > 0 && (
        <>
          <p className="atencion">{avisarSinTubo(sinTubo)}</p>
          <p role="status">{explicar(mejora, mejor.semitonos, mejor.caben, notas.length)}</p>
          <div className="botones">
            {mejora && (
              <button
                type="button"
                disabled={ocupado}
                onClick={() => void cambiarA(mejor.semitonos)}
              >
                Cambiar al mejor tono ({conSigno(mejor.semitonos)})
              </button>
            )}
            <button
              type="button"
              className="secundario"
              onClick={() => usarNotas.getState().elegirSinTubo()}
            >
              Elegir las que no tienen tubo
            </button>
            <button
              type="button"
              className="secundario"
              disabled={!faltan.length}
              onClick={() => ponerTubos([...tubos, ...faltan])}
            >
              Añadir los tubos que faltan ({faltan.length})
            </button>
          </div>
        </>
      )}
      {transportando && (
        <Avance
          progreso={trabajo?.progreso ?? 0}
          mensaje={trabajo?.mensaje ?? "En espera"}
          cancelar={trabajo && trabajo.estado !== "completado" ? () => void cancelar() : undefined}
        />
      )}
      {error && <AvisoError error={error} />}
      <details className="ayuda">
        <summary>Cuántas notas caben en cada tono</summary>
        <p>Al elegir uno cambian a la vez la canción y las notas.</p>
        <ul className="tonos">
          {tonos.map((tono) => (
            <li key={tono.semitonos}>
              <button
                type="button"
                className="secundario"
                aria-label={`${enSemitonos(tono.semitonos)}: caben ${tono.caben} de ${notas.length}`}
                aria-pressed={tono.semitonos === semitonos}
                disabled={ocupado}
                onClick={() => void cambiarA(tono.semitonos)}
              >
                <strong>{conSigno(tono.semitonos)}</strong>
                <span>
                  {tono.caben} de {notas.length}
                </span>
                <meter min={0} max={notas.length} value={tono.caben} />
              </button>
            </li>
          ))}
        </ul>
      </details>
    </>
  );
}

function explicar(mejora: boolean, semitonos: number, caben: number, total: number): string {
  if (!mejora) {
    return "En ningún otro tono caben más. Puedes cambiar de octava las que no tienen tubo o añadir tubos.";
  }
  const donde = semitonos === 0 ? "En el tono original" : `Con ${enSemitonos(semitonos)}`;
  return caben === total ? `${donde} caben todas.` : `${donde} caben ${caben} de ${total}.`;
}
