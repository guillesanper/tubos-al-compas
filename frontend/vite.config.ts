import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig({
  // Rutas relativas: la clave de la sesión forma parte de la dirección.
  base: "./",
  plugins: [react()],
  build: { target: "es2023" },
  test: { include: ["src/**/*.test.ts"] },
});
