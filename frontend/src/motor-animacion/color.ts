/** Colores del dibujo, iguales a los de la interfaz. */

export const FONDO = "#f3f6f7";
export const PAPEL = "#ffffff";
export const TINTA = "#17303a";
export const TINTA_SUAVE = "#4b626b";
export const LINEA = "#b9c8cd";

/** Luminancia relativa de un color `#rrggbb`, según WCAG. */
function luminancia(color: string): number {
  const canal = (inicio: number) => {
    const valor = Number.parseInt(color.slice(inicio, inicio + 2), 16) / 255;
    return valor <= 0.04045 ? valor / 12.92 : ((valor + 0.055) / 1.055) ** 2.4;
  };
  return 0.2126 * canal(1) + 0.7152 * canal(3) + 0.0722 * canal(5);
}

export function contraste(a: string, b: string): number {
  const [la, lb] = [luminancia(a), luminancia(b)];
  return (Math.max(la, lb) + 0.05) / (Math.min(la, lb) + 0.05);
}

/** Color de texto que mejor se lee sobre `fondo`. */
export function textoSobre(fondo: string): string {
  return contraste(PAPEL, fondo) >= contraste(TINTA, fondo) ? PAPEL : TINTA;
}
