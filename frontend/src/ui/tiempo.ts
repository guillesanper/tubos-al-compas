/** Segundos como `1:05`. Antes del segundo 0 es una cuenta atrás: `−0:02`. */
export function formatearTiempo(t: number): string {
  const segundos = Math.floor(t);
  const total = Math.abs(segundos);
  const resto = String(total % 60).padStart(2, "0");
  return `${segundos < 0 ? "−" : ""}${Math.floor(total / 60)}:${resto}`;
}
