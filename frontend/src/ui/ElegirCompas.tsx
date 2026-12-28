import { COMPASES, type TipoCompas } from "../ritmo/cuentas";

interface Datos {
  /** Distinto en cada sitio donde se pregunta. */
  nombre: string;
  elegido: TipoCompas;
  desactivado?: boolean;
  alElegir: (tipo: TipoCompas) => void;
}

export function ElegirCompas({ nombre, elegido, desactivado, alElegir }: Datos) {
  return (
    <fieldset disabled={desactivado}>
      <legend>Compás</legend>
      {COMPASES.map((tipo) => (
        <label key={`${tipo.numerador}/${tipo.denominador}`}>
          <input
            type="radio"
            name={nombre}
            checked={
              tipo.numerador === elegido.numerador && tipo.denominador === elegido.denominador
            }
            onChange={() => alElegir(tipo)}
          />
          {tipo.numerador}/{tipo.denominador}
        </label>
      ))}
    </fieldset>
  );
}
