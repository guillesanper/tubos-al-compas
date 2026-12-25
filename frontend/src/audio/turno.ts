/** Solo suena un reproductor a la vez: al empezar uno, se pausa el otro. */

let pausarActual: (() => void) | null = null;

export function tomarTurno(pausar: () => void): void {
  if (pausarActual !== pausar) pausarActual?.();
  pausarActual = pausar;
}
