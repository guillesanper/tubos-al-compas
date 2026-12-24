import regular from "@fontsource/lexend/files/lexend-latin-400-normal.woff2?url";
import seminegrita from "@fontsource/lexend/files/lexend-latin-600-normal.woff2?url";
import { PESOS_LEXEND } from "../motor-animacion/dibujar";

const ARCHIVOS: Record<(typeof PESOS_LEXEND)[number], string> = {
  400: regular,
  600: seminegrita,
};

/** Un worker no hereda la letra de la página: hay que cargarla en él. */
export async function cargarLetra(letras: FontFaceSet): Promise<void> {
  await Promise.all(
    PESOS_LEXEND.map(async (peso) => {
      const letra = new FontFace("Lexend", `url("${ARCHIVOS[peso]}")`, { weight: String(peso) });
      letras.add(await letra.load());
    }),
  );
}
