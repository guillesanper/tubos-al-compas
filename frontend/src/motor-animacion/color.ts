/** Cuentas con colores `#rrggbb`. Las sombras y los brillos salen siempre del color del tubo. */

export const BLANCO = "#ffffff";
export const NEGRO = "#000000";

function canales(color: string): [number, number, number] {
  const valor = Number.parseInt(color.slice(1), 16);
  return [valor >> 16, (valor >> 8) & 255, valor & 255];
}

/** `parte` va de 0, que da `a`, a 1, que da `b`. */
export function mezclar(a: string, b: string, parte: number): string {
  const otro = canales(b);
  const mezcla = canales(a).map((canal, i) => Math.round(canal + (otro[i]! - canal) * parte));
  return `#${mezcla.map((canal) => canal.toString(16).padStart(2, "0")).join("")}`;
}

export const aclarar = (color: string, parte: number) => mezclar(color, BLANCO, parte);
export const oscurecer = (color: string, parte: number) => mezclar(color, NEGRO, parte);

export function conOpacidad(color: string, opacidad: number): string {
  return `rgba(${canales(color).join(", ")}, ${opacidad})`;
}

/** Lo claro que se ve un color, de 0 a 1. */
export function claridad(color: string): number {
  const [rojo, verde, azul] = canales(color);
  return (0.3 * rojo + 0.59 * verde + 0.11 * azul) / 255;
}

/** Color del plástico. Un negro puro no admite sombras: se aclara un poco para darle volumen. */
export function plastico(color: string): string {
  return aclarar(color, 0.2 * Math.max(0, 1 - claridad(color) / 0.2));
}

/** Color de las marcas que lleva un tubo: blancas o, si el tubo es muy claro, oscuras. */
export function colorDeMarca(color: string): string {
  return claridad(color) > 0.8 ? oscurecer(color, 0.62) : "#f6f8f8";
}

/** Luminancia relativa, según WCAG. */
function luminancia(color: string): number {
  const [rojo, verde, azul] = canales(color).map((canal) => {
    const valor = canal / 255;
    return valor <= 0.04045 ? valor / 12.92 : ((valor + 0.055) / 1.055) ** 2.4;
  }) as [number, number, number];
  return 0.2126 * rojo + 0.7152 * verde + 0.0722 * azul;
}

export function contraste(a: string, b: string): number {
  const [la, lb] = [luminancia(a), luminancia(b)];
  return (Math.max(la, lb) + 0.05) / (Math.min(la, lb) + 0.05);
}
