/** Los fondos que se pueden elegir y los colores de lo que se dibuja sobre ellos. */

export const FONDOS = ["oscuro", "blanco"] as const;
export type Fondo = (typeof FONDOS)[number];

export interface Tema {
  /** Arriba y abajo. */
  fondo: readonly [string, string];
  /** Título y progreso. */
  tinta: string;
  /** Pulsos. */
  linea: string;
  /** Parte del progreso que falta. */
  pendiente: string;
  compas: string;
  /** Número de compás, sobre el color `compas`. */
  numero: string;
  /** Opacidad del carril de cada tubo junto a la boca. */
  carril: number;
  /** Cuánto se aclara el color del tubo en el destello. Sobre blanco no se vería. */
  brilloDestello: number;
  chispa: string | null;
  /** Lo que cambia sobre una imagen, donde los colores de siempre se perderían. */
  sobreImagen: Pick<Tema, "linea" | "pendiente" | "compas" | "numero">;
}

export const TEMAS: Readonly<Record<Fondo, Tema>> = {
  oscuro: {
    fondo: ["#1a2338", "#090c15"],
    tinta: "#ffffff",
    linea: "rgba(255, 255, 255, 0.18)",
    pendiente: "rgba(255, 255, 255, 0.18)",
    compas: "#959aa3",
    numero: "#0b1020",
    carril: 0.16,
    brilloDestello: 0.3,
    chispa: "#ffffff",
    sobreImagen: {
      linea: "rgba(255, 255, 255, 0.62)",
      pendiente: "rgba(255, 255, 255, 0.35)",
      compas: "#e6e9ee",
      numero: "#0b1020",
    },
  },
  blanco: {
    fondo: ["#ffffff", "#f1f5f6"],
    tinta: "#17303a",
    linea: "rgba(23, 48, 58, 0.2)",
    pendiente: "rgba(23, 48, 58, 0.2)",
    compas: "#5f747d",
    numero: "#ffffff",
    carril: 0.13,
    brilloDestello: 0,
    chispa: null,
    sobreImagen: {
      linea: "rgba(23, 48, 58, 0.7)",
      pendiente: "rgba(23, 48, 58, 0.35)",
      compas: "#2b3f48",
      numero: "#ffffff",
    },
  },
};

export function elegirTema(fondo: Fondo, conImagen: boolean): Tema {
  const tema = TEMAS[fondo];
  return conImagen ? { ...tema, ...tema.sobreImagen } : tema;
}
