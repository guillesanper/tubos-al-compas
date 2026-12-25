import { type ReactNode, useEffect, useRef } from "react";

interface Propiedades {
  abierto: boolean;
  /** El identificador de su título. */
  titulo: string;
  /** Si lleva dos columnas. */
  ancho?: boolean;
  /** Con Escape. */
  alCancelar: () => void;
  children: ReactNode;
}

/** Una pregunta que hay que responder antes de seguir con lo demás. */
export function Dialogo({ abierto, titulo, ancho, alCancelar, children }: Propiedades) {
  const dialogo = useRef<HTMLDialogElement>(null);

  useEffect(() => {
    if (abierto) dialogo.current?.showModal();
    else dialogo.current?.close();
  }, [abierto]);

  return (
    <dialog
      ref={dialogo}
      className={ancho ? "ancho" : undefined}
      aria-labelledby={titulo}
      onCancel={(evento) => {
        evento.preventDefault();
        alCancelar();
      }}
    >
      {abierto && children}
    </dialog>
  );
}
