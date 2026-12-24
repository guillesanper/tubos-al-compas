import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig(({ mode }) => ({
  // Rutas relativas: la clave de la sesión forma parte de la dirección.
  base: "./",
  plugins: [react()],
  worker: { format: "es" },
  build: {
    target: "es2023",
    // La página que prueba la exportación se compila aparte: no va en la aplicación.
    ...(mode === "comprobacion" && {
      outDir: "../build/comprobacion",
      emptyOutDir: true,
      rolldownOptions: { input: "comprobacion/index.html" },
    }),
  },
  test: { include: ["src/**/*.test.ts"] },
}));
