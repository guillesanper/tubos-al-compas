import { beforeEach, expect, test } from "vitest";
import { bien, publicar, trabajo } from "../puente/puente.prueba";
import { usarImportacion } from "./importacion";

const CANCION = { nombre: "Canción", audio: "http://x/medios/1", duracion: 60, sha256: "ab" };

beforeEach(() => usarImportacion.setState(usarImportacion.getInitialState(), true));

test("guarda la canción importada", async () => {
  const pasos = [
    trabajo({ progreso: 0.5 }),
    trabajo({ estado: "completado", progreso: 1, resultado: CANCION }),
  ];
  publicar({
    importar_cancion: () => bien({ job_id: "1" }),
    consultar_trabajo: () => bien(pasos.shift()!),
  });
  await usarImportacion.getState().importar();
  expect(usarImportacion.getState()).toMatchObject({
    importado: CANCION,
    ocupada: false,
    error: null,
  });
});

test("cerrar el diálogo no cambia nada", async () => {
  usarImportacion.setState({ importado: CANCION });
  publicar({ importar_cancion: () => bien({ job_id: null }) });
  await usarImportacion.getState().importar();
  expect(usarImportacion.getState()).toMatchObject({
    importado: CANCION,
    ocupada: false,
    error: null,
  });
});

test("un archivo dañado muestra su error y conserva la canción anterior", async () => {
  usarImportacion.setState({ importado: CANCION });
  const error = { codigo: "audio_danado", mensaje: "Está dañado.", solucion: "Busca otra copia." };
  publicar({
    importar_cancion: () => bien({ job_id: "1" }),
    consultar_trabajo: () => bien(trabajo({ estado: "error", error })),
  });
  await usarImportacion.getState().importar();
  expect(usarImportacion.getState()).toMatchObject({ importado: CANCION, ocupada: false, error });
});

test("se puede cancelar", async () => {
  let cancelado = false;
  publicar({
    importar_cancion: () => bien({ job_id: "1" }),
    consultar_trabajo: () => bien(trabajo({ estado: cancelado ? "cancelado" : "en_curso" })),
    cancelar_trabajo: () => {
      cancelado = true;
      return bien(trabajo({}));
    },
  });
  const importacion = usarImportacion.getState().importar();
  await expect.poll(() => usarImportacion.getState().trabajo).not.toBeNull();
  await usarImportacion.getState().cancelar();
  await importacion;
  expect(usarImportacion.getState()).toMatchObject({ importado: null, ocupada: false });
});
