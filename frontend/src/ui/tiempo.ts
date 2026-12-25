/** Segundos como `1:05`. Antes del segundo 0 es una cuenta atrás: `−0:02`. */
export function formatearTiempo(t: number): string {
  // Al abrir un audio de 20 s, el navegador puede decir que dura 19,99998.
  const segundos = Math.floor(t + 0.001);
  const total = Math.abs(segundos);
  const resto = String(total % 60).padStart(2, "0");
  return `${segundos < 0 ? "−" : ""}${Math.floor(total / 60)}:${resto}`;
}

/** Con milésimas, para marcar un punto: `1:05,250`. */
export function formatearInstante(t: number): string {
  const milesimas = Math.round(t * 1000);
  const minutos = Math.floor(milesimas / 60_000);
  const [segundos, resto] = [Math.floor((milesimas % 60_000) / 1000), milesimas % 1000];
  return `${minutos}:${String(segundos).padStart(2, "0")},${String(resto).padStart(3, "0")}`;
}
