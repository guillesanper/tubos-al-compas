/** Los fondos que se pueden elegir y los colores de lo que se dibuja sobre ellos. */

export const FONDOS = ["oscuro", "blanco"] as const;
export type Fondo = (typeof FONDOS)[number];

export interface Tema {
  /** Arriba y abajo. */
  fondo: readonly [string, string];
  /** Título y progreso. */
  tinta: string;
  /** Pulsos y parte del progreso que falta. */
  linea: string;
  compas: string;
  /** Número de compás, sobre el color `compas`. */
  numero: string;
  /** Opacidad del carril de cada tubo junto a la boca. */
  carril: number;
  /** Cuánto se aclara el color del tubo en el destello. Sobre blanco no se vería. */
  brilloDestello: number;
  chispa: string | null;
}

export const TEMAS: Readonly<Record<Fondo, Tema>> = {
  oscuro: {
    fondo: ["#1a2338", "#090c15"],
    tinta: "#ffffff",
    linea: "rgba(255, 255, 255, 0.18)",
    compas: "#959aa3",
    numero: "#0b1020",
    carril: 0.16,
    brilloDestello: 0.3,
    chispa: "#ffffff",
  },
  blanco: {
    fondo: ["#ffffff", "#f1f5f6"],
    tinta: "#17303a",
    linea: "rgba(23, 48, 58, 0.2)",
    compas: "#5f747d",
    numero: "#ffffff",
    carril: 0.13,
    brilloDestello: 0,
    chispa: null,
  },
};
