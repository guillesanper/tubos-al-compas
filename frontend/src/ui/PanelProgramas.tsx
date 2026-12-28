import { usarAplicacion } from "../estado/aplicacion";

export function PanelProgramas() {
  const { trabajo, programas, comprobando, comprobar, cancelar } = usarAplicacion();

  return (
    <section className="panel">
      <h2>Programas de audio y vídeo</h2>
      <p>La aplicación usa FFmpeg y Rubber Band. Comprueba que están listos en este equipo.</p>
      {programas && (
        <dl>
          {programas.map(({ nombre, version }) => (
            <div key={nombre}>
              <dt>{nombre}</dt>
              <dd>versión {version}</dd>
            </div>
          ))}
        </dl>
      )}
      {comprobando && (
        <div className="avance">
          <progress aria-label="Progreso" value={trabajo?.progreso ?? 0} />
          <span role="status">{trabajo?.mensaje ?? "En espera"}</span>
        </div>
      )}
      {!comprobando && trabajo?.estado === "cancelado" && <p>Comprobación cancelada.</p>}
      {comprobando ? (
        <button type="button" onClick={() => void cancelar()}>
          Cancelar
        </button>
      ) : (
        <button className="secundario" type="button" onClick={() => void comprobar()}>
          Comprobar programas
        </button>
      )}
    </section>
  );
}
