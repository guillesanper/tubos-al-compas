import seminegrita from "@fontsource/lexend/files/lexend-latin-600-normal.woff2?url";
import extranegrita from "@fontsource/lexend/files/lexend-latin-800-normal.woff2?url";
import { PESOS_LEXEND } from "../motor-animacion/letra";

const ARCHIVOS: Record<(typeof PESOS_LEXEND)[number], string> = {
  600: seminegrita,
  800: extranegrita,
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
