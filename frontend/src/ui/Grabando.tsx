import { useEffect, useState } from "react";
import { usarGrabacion } from "../estado/grabacion";
import { REJILLAS, usarNotas } from "../estado/notas";
import { usarProyecto } from "../estado/proyecto";
import type { Ritmo } from "../puente/contratos";
import { pulsosPorMinuto } from "../ritmo/cuentas";

/** La cuenta atrás y, después, qué pasará con lo que se toca. */
export function Grabando({ ritmo }: { ritmo: Ritmo }) {
  const cuantas = usarGrabacion((estado) => estado.toma.length);
  const rejilla = usarNotas((estado) => estado.rejilla);
  const faltan = usarCuentaAtras(ritmo);
  const { nombre } = REJILLAS.find(({ ticks }) => ticks === rejilla)!;

  return (
    <p role="status" className="grabacion">
      <strong>{faltan > 0 ? `Prepárate: ${faltan}` : "Grabando"}</strong>
      {` ${cuantas} ${cuantas === 1 ? "nota" : "notas"} en la toma. `}
      {rejilla === 1
        ? "Se quedarán donde las toques."
        : `Al terminar se ajustarán a: ${nombre.toLowerCase()}.`}
    </p>
  );
}

/** Los pulsos que faltan para empezar. */
function usarCuentaAtras(ritmo: Ritmo): number {
  const [faltan, ponerFaltan] = useState(() => contarPulsos(ritmo));
  useEffect(() => {
    let pedido = 0;
    const mirar = () => {
      const ahora = contarPulsos(ritmo);
      ponerFaltan(ahora);
      if (ahora > 0) pedido = requestAnimationFrame(mirar);
    };
    mirar();
    return () => cancelAnimationFrame(pedido);
  }, [ritmo]);
  return faltan;
}

function contarPulsos(ritmo: Ritmo): number {
  const { reproductor } = usarProyecto.getState();
  if (!reproductor?.falta) return 0;
  const segundos = reproductor.falta * (reproductor.marcha?.velocidad ?? 1);
  // Con el margen para programar el sonido, al principio falta un poco más de un compás.
  return Math.max(1, Math.ceil((segundos * pulsosPorMinuto(ritmo)) / 60 - 0.2));
}
