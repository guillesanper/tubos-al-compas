import "@fontsource/lexend/latin-400.css";
import "@fontsource/lexend/latin-600.css";
import "@fontsource/lexend/latin-800.css";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { Aplicacion } from "./ui/Aplicacion";
import "./ui/estilos.css";

createRoot(document.getElementById("raiz")!).render(
  <StrictMode>
    <Aplicacion />
  </StrictMode>,
);
