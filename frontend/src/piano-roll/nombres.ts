const NOMBRES = ["Do", "Do♯", "Re", "Re♯", "Mi", "Fa", "Fa♯", "Sol", "Sol♯", "La", "La♯", "Si"];

export const esNegra = (midi: number) => NOMBRES[midi % 12]!.endsWith("♯");

/** Con su octava: la nota MIDI 60 es Do4. */
export const nombrar = (midi: number) => `${NOMBRES[midi % 12]}${Math.floor(midi / 12) - 1}`;
