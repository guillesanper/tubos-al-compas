# Desarrollo

## Comandos

| Para | Orden |
|---|---|
| Preparar Windows | `powershell -ExecutionPolicy Bypass -File preparar.ps1` |
| Preparar Linux | `sudo apt install ffmpeg rubberband-cli`, `uv sync`, `npm --prefix frontend ci` |
| Compilar la interfaz | `npm --prefix frontend run build` |
| Abrir la aplicación | `uv run tubos` |
| Comprobar que arranca | `uv run tubos --comprobar-arranque` |
| Pruebas de Python | `uv run pytest` |
| Pruebas de TypeScript | `npm --prefix frontend test` |
| Estilo de Python | `uv run ruff check` y `uv run ruff format` |
| Regenerar los tipos | `uv run python -m tubos.contratos.generar` |
| Crear la demostración para escucharla | `uv run python herramientas/crear_demostracion.py` (la deja en `build/demostracion`) |
| Exportar la demostración con audio y medirla | `uv run python herramientas/exportacion.py` (la deja en `build/exportacion`). Con `--alto 720` y `--fps 30` se cambia el formato, con `--navegador` se usa Chrome o Edge y con `--ffmpeg` se quita WebCodecs para usar el plan B |
| Medir la sincronía de un vídeo | `uv run python herramientas/verificar_sincronia.py video.mp4`, con un vídeo exportado de la demostración o de la medida larga |
| Exportar 5 minutos y medir sincronía, tiempo y memoria | `uv run python herramientas/medida_larga.py`, y otra vez con `--ffmpeg`. Admite `--navegador`, `--alto`, `--fps` y `--segundos`. Con `--imagen clara` pone una imagen de fondo, y con `--ffmpeg --desglose` dice en qué se va el tiempo |
| Importar una canción y medir el tiempo y la memoria | `uv run python herramientas/importacion.py "canción.mp3"`. Sin archivo, crea una de 10 minutos en los cuatro formatos; `--segundos` cambia la duración |
| Transportar una canción y medir el tiempo, la memoria y el desfase | `uv run python herramientas/transporte.py "canción.mp3"`. Sin archivo, crea una de 10 minutos; `--segundos` y `--semitonos` lo cambian |
| Medir cuánto acierta la detección del ritmo | `uv run python herramientas/medir_deteccion.py`. Sin archivos, usa canciones inventadas de siete estilos; `--semillas`, `--segundos` y `--cambios` dicen cuántas y cómo. Con archivos, dice qué encuentra en ellos |
| Crear el paquete de Windows | `powershell -ExecutionPolicy Bypass -File instalador\compilar.ps1`, después de `preparar.ps1` (lo deja en `build\paquete`) |
| Crear el MSI | `powershell -ExecutionPolicy Bypass -File instalador\compilar-msi.ps1`, después de crear el paquete. Necesita .NET (`winget install Microsoft.DotNet.SDK.8`) y descarga WiX. Lo deja en `build\TubosAlCompas.msi` |
| Usar la aplicación empaquetada como un usuario | `uv run python herramientas/recorrido.py ruta\al\TubosAlCompas.exe`, solo en Windows |
| Leer los avisos de un arranque estropeado | `uv run python herramientas/averias.py ruta\al\TubosAlCompas.exe`, solo en Windows y como administrador |
| Instalar, actualizar y desinstalar buscando restos | `uv run python herramientas/instalacion.py anterior.msi nueva.msi`. Solo en Actions: quita la aplicación si está instalada |
| Ver las imágenes de fondo que usan las pruebas | `uv run python herramientas/imagenes_de_prueba.py carpeta` |
| Medir el motor de dibujo | `npm --prefix frontend run dev` y abrir `http://localhost:5173/medida/`, `/medida/?fondo=blanco` o, con 13 tubos, `/medida/?tubos=13`. Con `imagen`, como en `/medida/?tubos=13&imagen`, pone una detrás |
| Medir el piano roll con 1000 notas | Igual, en `http://localhost:5173/medida/piano-roll.html` |

En Linux la ventana necesita además GTK y WebKit. Sirve para una comprobación
rápida, pero no equivale a probar en WebView2.

`uv run pytest` exporta vídeos cortos de verdad y maneja la interfaz en un navegador: necesita
FFmpeg, npm, Chrome, Chromium o Edge con H.264, y la interfaz compilada.

En Actions hay dos flujos más, que se inician a mano: «Medida de 5 minutos» y «Pruebas a fondo». Este
último recorre la aplicación empaquetada, prueba el instalador con dos versiones y un usuario sin
permisos, y transporta canciones largas. Se puede elegir solo una parte.

`herramientas/principio_a_fin.py` hace el vídeo de una canción propia usando solo la interfaz. Lo ejecutan
`pruebas/test_pantalla.py`, con los diálogos simulados, y `herramientas/recorrido.py`, con los de Windows. Si cambia
el texto de un botón, hay que cambiarlo también ahí y en la [guía](GUIA.md).

En las pruebas de la pantalla no se busca el ritmo al abrir una canción, salvo en las que piden `buscar_el_ritmo`.

## Cómo está organizado

- `backend/tubos/servidor`: servidor en 127.0.0.1 con puerto y clave nuevos en
  cada sesión. Solo entrega los archivos de su registro y solo escribe en las
  recepciones abiertas, que es por donde llega el vídeo, o en la entrada de FFmpeg, que
  es por donde llegan los fotogramas del plan B.
- `backend/tubos/trabajos`: tareas largas con `job_id`, progreso y cancelación.
  Cancelar termina también los programas externos y sus procesos hijos.
- `backend/tubos/api`: funciones que la interfaz puede llamar. Solo datos
  pequeños; el audio y el vídeo van por el servidor.
- `backend/tubos/contratos`: modelos Pydantic, fuente de los tipos de TypeScript.
- `backend/tubos/musica`: mapa de tempo, compases, ajuste del ritmo y construcción de la escena.
- `backend/tubos/audio`: síntesis con NumPy, canción de demostración, importación de
  canciones al WAV canónico y transporte. `formatos` comprueba que el archivo está entero y
  `almacen` guarda las canciones y los transportes de la sesión.
- `backend/tubos/proyecto`: el archivo `.tubos`, la copia automática y la pregunta al cerrar.
- `backend/tubos/midi`: exportar las notas a un `.mid` e importarlas. `lectura` trata el archivo como no
  fiable, y `lecturas` guarda el último leído, para que por el puente solo vaya la pista elegida.
- `backend/tubos/imagen`: la imagen de fondo. `preparacion` trata el archivo como no fiable y lo deja en un
  PNG de 1920 × 1080 como mucho, y `almacen` guarda las preparadas en la sesión.
- `backend/tubos/exportacion`: elección de la carpeta, plan B con FFmpeg, unión del vídeo
  y el audio en el archivo final, y copia del audio transportado.
- `backend/tubos/instrumentos`: los tubos, con su nota, nombre, color y longitud.
- `frontend/src/puente`: llamadas al backend y tipos generados.
- `frontend/src/motor-animacion`: dibujo de la escena en un instante, sin React ni DOM.
- `frontend/medida`: página para medir el motor. No forma parte de la aplicación.
- `frontend/src/audio`: descarga y reproducción del audio, el reloj de la vista previa y el
  cambio entre la canción original y la transportada.
- `frontend/src/ritmo`: cuentas al marcar el ritmo y dibujo de la forma de onda, sin React.
- `frontend/src/piano-roll`: cambios sobre las notas, gestos del ratón y dibujo, sin React ni estado.
- `frontend/src/exportador`: elección de la vía, y creación del vídeo o de sus
  fotogramas en un worker y su envío al servidor.
- `frontend/comprobacion`: página con la que las pruebas exportan un vídeo. No forma
  parte de la aplicación.
- `frontend/src/estado` y `frontend/src/ui`: estado y pantallas.
- `instalador`: receta de PyInstaller, licencias que acompañan al paquete, MSI y sus
  comprobaciones.
- `herramientas/externas.json`: versión, dirección y SHA-256 de FFmpeg y Rubber Band.

Las demás carpetas están reservadas para los bloques siguientes.

## Decisiones cerradas

No se cambian sin consultar al autor. El detalle está en el
[plan](PLAN_FASE_0.md), sección 2.

- Python 3.12, pywebview y Pydantic. React, TypeScript, Vite y Zustand.
- Un único motor de dibujo en TypeScript para vista previa, aula y vídeo.
- Exportación con WebCodecs y, como plan B, FFmpeg con x264.
- Transporte con Rubber Band, siempre desde el audio original.
- Nada de Base64 por el puente.
- PyInstaller en modo onedir y MSI por usuario con WiX 5.0.2.

## Identidad del instalador

- `UpgradeCode`: `250470F4-9605-4190-AD7D-A0A55A413958`. **No se cambia nunca**, ni al cambiar el
  nombre o la versión: con otro, Windows instalaría la versión nueva sin quitar la anterior.
- Al publicar una versión hay que subir `__version__`, en `backend/tubos/__init__.py`, y la de
  `pyproject.toml`. Windows solo compara los tres primeros números.

## Reglas

- Todo el trabajo va a la rama `master`, una [fase](FASES.md) cada vez. Al
  terminarla, el autor la aprueba antes de empezar la siguiente.
- Commits, documentación e interfaz en español.
- No subir canciones comerciales, binarios externos, vídeos ni instaladores.
- No añadir dependencias sin anotar abajo para qué sirven y su licencia.
- Código por módulos, sin archivos que concentren toda la lógica.
- Los errores dicen qué ha pasado y cómo resolverlo.
- Si un criterio no se cumple, se dice con las medidas. No se rebaja.
- Nada se da por probado en Windows si solo se ha probado en Linux.

## Dependencias

Las versiones exactas están en `uv.lock` y `frontend/package-lock.json`.

| Dependencia | Para qué | Licencia |
|---|---|---|
| pywebview | Ventana de escritorio con WebView2 | BSD-3-Clause |
| Pydantic | Contratos y validación | MIT |
| React, Zustand | Interfaz y estado | MIT |
| Mediabunny | Escribir el MP4 de la exportación | MPL-2.0 |
| Lexend (Fontsource) | Tipografía, incluida para funcionar sin conexión | OFL-1.1 |
| hatchling | Construir el paquete de Python | MIT |
| NumPy | Síntesis de la demostración | BSD-3-Clause, con partes 0BSD, MIT, Zlib y CC0-1.0 |
| mido | Leer y escribir archivos MIDI | MIT |
| packaging | La usa mido | Apache-2.0 o BSD-2-Clause |
| Pillow | Leer, girar y reducir la imagen de fondo | MIT-CMU. Su texto incluye el de las bibliotecas que trae: libjpeg-turbo, libwebp, zlib, Little CMS… |
| pytest, Ruff | Pruebas y estilo | MIT |
| PyInstaller | Crear el paquete. Su arranque va dentro del ejecutable | GPL-2.0 o posterior, con una excepción que permite usarlo con cualquier licencia |
| psutil | Medir la memoria en las herramientas. No llega a la aplicación | BSD-3-Clause |
| websockets | Manejar el navegador en las pruebas de la pantalla. No llega a la aplicación | BSD-3-Clause |
| Vite, Vitest | Compilación y pruebas de la interfaz | MIT |
| TypeScript | Lenguaje de la interfaz | Apache-2.0 |
| WiX 5.0.2 | Crear el MSI. No llega a la aplicación | MS-RL |
| uv | Entorno y archivo de bloqueo de Python | MIT o Apache-2.0 |
| FFmpeg (programa aparte) | Audio y vídeo | GPL-3.0 |
| Rubber Band (programa aparte) | Transporte | GPL-2.0 o posterior |

Mediabunny trae los tipos `@types/dom-webcodecs` y
`@types/dom-mediacapture-transform` (MIT), que no llegan a la aplicación.

El paquete lleva además lo que traen esas dependencias. `instalador/licencias.py` reúne todas
las licencias en su carpeta `licencias`, y falla si alguna no tiene texto. Los de
`instalador/licencias` son los que faltan en sus paquetes: proxy_tools, lo que
incorpora Python, las bibliotecas de WebView2 y libsndfile (LGPL-2.1), que viene con Rubber Band.
