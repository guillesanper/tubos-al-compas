import type { ErrorApi } from "../puente/contratos";

export function AvisoError({ error }: { error: ErrorApi }) {
  return (
    <section className="aviso" role="alert">
      <strong>{error.mensaje}</strong>
      <p>{error.solucion}</p>
    </section>
  );
}
