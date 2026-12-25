interface Datos {
  progreso: number;
  mensaje: string;
  cancelar?: () => void;
}

export function Avance({ progreso, mensaje, cancelar }: Datos) {
  return (
    <>
      <div className="avance">
        <progress aria-label="Progreso" value={progreso} />
        <span role="status">{mensaje}</span>
      </div>
      {cancelar && (
        <button type="button" className="secundario" onClick={cancelar}>
          Cancelar
        </button>
      )}
    </>
  );
}
