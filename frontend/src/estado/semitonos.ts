/** Semitonos con su signo: «+2», «−3» o «0». */
export function conSigno(semitonos: number, menos = "−"): string {
  if (semitonos === 0) return "0";
  return `${semitonos > 0 ? "+" : menos}${Math.abs(semitonos)}`;
}

export function enSemitonos(semitonos: number): string {
  return `${conSigno(semitonos)} ${Math.abs(semitonos) === 1 ? "semitono" : "semitonos"}`;
}
