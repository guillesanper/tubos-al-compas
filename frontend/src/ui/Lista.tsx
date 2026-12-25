export function Lista({ frases }: { frases: readonly string[] }) {
  if (!frases.length) return null;
  return (
    <ul>
      {frases.map((frase) => (
        <li key={frase}>{frase}</li>
      ))}
    </ul>
  );
}
