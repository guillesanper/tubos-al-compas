# Fases de trabajo

Los bloques del [plan](PLAN_FASE_0.md) divididos en fases pequeñas. Cada una se
hace en una sesión nueva, deja `master` funcionando y con las pruebas en verde,
y termina con la aprobación del autor.

Para trabajar en una fase basta con leer [DESARROLLO.md](DESARROLLO.md), su
apartado en este documento y las secciones del plan que se indican. No hace
falta leer el resto del código.

Al cerrar una fase se marca aquí, se anota lo que la siguiente necesita saber y
se entrega al autor el texto de relevo.

| Fase | Contenido | Estado |
|---|---|---|
| 1 | Esqueleto | Hecha y aprobada |
| 2A | Tiempo, tubos y escena | Hecha y aprobada |
| 2B | Motor de dibujo | Hecha y aprobada |
| 2C | Demostración sintetizada | Hecha y aprobada |
| 2D | Reproductor | Hecha y aprobada |
| 3A | Exportación con WebCodecs | Hecha, pendiente de que el autor la apruebe |
| 3B | Audio, unión y archivo final | Pendiente |
| 3C | Plan B con FFmpeg | Pendiente |
| 3D | Verificador y medidas de 5 minutos | Pendiente |
| 4A | Importar y decodificar | Pendiente |
| 4B | Transporte y caché | Pendiente |
| 4C | Pantalla de transporte | Pendiente |
| 5A | Paquete con PyInstaller | Pendiente |
| 5B | MSI | Pendiente |

## Bloque 2. Animación y audio

### 2A. Tiempo, tubos y escena

Leer: plan, secciones 5 y 6 (bloque 2).
Trabajo en: `backend/tubos/musica`, `backend/tubos/instrumentos`, `backend/tubos/contratos`.

- Mapa de tempo: ticks a segundos y al revés, con cambios de tempo.
- Compases y pulsos, incluidos 6/8, 9/8 y 12/8.
- Ocho tubos de Do4 a Do5 con nota MIDI, nombre, color y longitud proporcional.
- Contrato de la escena: tubos, golpes, pulsos, compases, título y duración.

**Terminada si:** hay pruebas de las conversiones y de los pulsos compuestos, y
los tipos de TypeScript están regenerados.

Para las fases siguientes:

- `Escena` llega al frontend con los tiempos ya en segundos. Los golpes se unen
  a su tubo por `midi`.
- El pulso número 1 cae en el mismo instante que su línea de compás.
- `longitud` es relativa al tubo de Do4, que mide 1. El de Do5 mide 0,5.
- La anticipación no está en la escena: es un ajuste de la vista. La fase 2B
  decide cómo la recibe `dibujar`.
- Las canciones se crean con `construir_escena`, en `backend/tubos/musica/escena.py`.
- El tempo se da siempre en negras por minuto, también en 6/8, 9/8 y 12/8.
- No hay anacrusa: el primer compás empieza en el tick 0, que es el segundo 0
  del audio.

### 2B. Motor de dibujo

Leer: plan, sección 5. Trabajo en: `frontend/src/motor-animacion`.

- `dibujar(contexto, escena, t, ajustes)` como función pura, sin React.
- Tubos, bloques que caen, destello, líneas de pulso y compás, progreso y título.
- Distinguir Fa y Sol también sin color.

**Terminada si:** hay pruebas de las fórmulas, el mismo `t` da la misma imagen
sin importar el orden, y la mediana a 1080p es menor de 8 ms o se informa de la
medida.

**Medida:** a 1080p y sin GPU (Chromium 159 en Linux, dibujo por software), la
mediana es de unos 2 ms por fotograma y el percentil 95 de unos 3 ms, con el
dibujo terminado. Falta medir en Windows con WebView2.

Para las fases siguientes:

- La anticipación llega en el cuarto argumento: `dibujar(contexto, escena, t,
  { anticipacion })`. Es obligatorio, para que la vista previa y el vídeo no usen
  valores distintos sin querer. El valor de partida está en `AJUSTES_INICIALES`:
  2 segundos.
- El tamaño sale de `contexto.canvas` y se dibuja en todo el lienzo. `dibujar`
  llama a `reset()`: no sirve de nada aplicar antes una escala o un recorte. En
  pantallas de alta densidad se aumenta el tamaño del lienzo.
- La letra Lexend tiene que estar cargada antes del primer fotograma, en los
  pesos de `PESOS_LEXEND`. En la página, con `document.fonts.load`; en un worker,
  con `FontFace` y `self.fonts.add`. Si falta, se dibuja con otra letra.
- `t` puede ser negativo. Un golpe en el segundo 0 solo se ve caer si la
  reproducción empieza en `t = -anticipacion`. Lo deciden las fases 2D y 3A.
- El mismo `t` da la misma imagen, píxel a píxel, en el mismo lienzo. Entre un
  worker y la página hay diferencias mínimas, de hasta 7 niveles de 255.
- Para medir: `npm --prefix frontend run dev` y abrir `/medida/`. La escena de
  esa página se crea con `herramientas/escena_de_medida.py`.

### 2C. Demostración sintetizada

Leer: plan, sección 6 (bloque 2). Trabajo en: `herramientas`, `backend/tubos/audio`.

- *Himno de la alegría* sintetizado con NumPy: audio en Re mayor, golpes en Do mayor.
- El audio se genera en el equipo y se entrega por el servidor. No se sube.

**Terminada si:** una prueba confirma que los ataques del audio coinciden con los
golpes de la escena.

**Medida:** los 62 ataques detectados en el audio coinciden con los 62 golpes. El
error máximo es de 0,063 ms, con una tolerancia de 5 ms.

Para las fases siguientes:

- `preparar_demostracion()`, en el puente, inicia un trabajo. Su resultado es una
  `Cancion`: `{ escena, audio }`. Se sigue con `seguirTrabajo`, igual que la
  comprobación de programas.
- `audio` es la dirección completa en el servidor local. Se puede pasar tal cual a
  `fetch` y después a `decodeAudioData`. Vale hasta que se cierra la aplicación.
- Cada llamada crea otro archivo, que dura toda la sesión. Hay que pedirla una vez
  y guardar el resultado en el estado, no pedirla cada vez que se reproduce.
- El audio es WAV de 16 bits, un canal y 48 000 Hz. Dura 38,4 segundos, lo mismo
  que la escena.
- El primer golpe cae en el segundo 0. Para verlo caer hay que empezar en
  `t = -anticipacion`, con el audio en silencio hasta `t = 0`.
- El audio suena un tono por encima de los golpes a propósito. No es un error.
- Los archivos que crea un trabajo y deben durar más que él se entregan con
  `Medios.publicar`, en `backend/tubos/servidor/medios.py`. También sirve para el
  bloque 4.
- `uv run python herramientas/crear_demostracion.py` deja el audio y la escena en
  `build/demostracion`, para revisarlos sin abrir la aplicación.
- La prueba compara la huella del audio. Si se cambian las notas, el tempo o el
  sonido a propósito, hay que actualizarla en `pruebas/test_demostracion.py`.

### 2D. Reproductor

Leer: plan, sección 5. Trabajo en: `frontend/src/audio`, `estado` y `ui`.

- Reproducir, pausar, detener y buscar, con `AudioContext` como reloj.
- Ajuste de latencia, anticipación, y nombres y colores de los tubos.

**Terminada si:** buscar un instante da la misma imagen que llegar reproduciendo
y el autor confirma la sensación de sincronía en Windows.

**Medida:** en Chromium en Linux, sin tarjeta de sonido, seis fotogramas tomados
en marcha son idénticos, píxel a píxel, a los que salen al buscar su instante. La
imagen no retrocede y se aparta del reloj del equipo entre 1 y 4 ms, según la
prueba. Falta valorar la sincronía en Windows, con sonido real.

Para las fases siguientes:

- Lo que se ve está en `usarReproduccion`, en `frontend/src/estado/reproduccion.ts`.
  Para exportar hacen falta `escena`, que ya lleva los nombres y colores elegidos,
  y `ajustes.anticipacion`. `cancion.escena` es la original, sin esos cambios.
- `ajustes.latencia` corrige los altavoces de este equipo. No se aplica al vídeo.
- La vista previa va de `t = -anticipacion` a `t = escena.duracion`. La exportación
  usa `t = n / fps`, que empieza en 0: el primer golpe no se vería caer. Si el vídeo
  lleva esa entrada, `t = n / fps - anticipacion` y el audio se retrasa lo mismo en
  la 3B. La 3A tiene que decidirlo con el autor.
- La letra se carga en la página con `usarLetra`, en `Reproductor.tsx`. Un worker
  no la hereda: tiene que cargarla él.
- El `AudioContext` da por oído lo que marca `getOutputTimestamp`, que ya cuenta la
  latencia que declara el sistema. La latencia de los ajustes se suma a esa.
- Los ajustes, nombres y colores se pierden al cerrar. El puerto cambia en cada
  sesión, así que `localStorage` no sirve: habría que guardarlos desde el backend.
- Los archivos `*.prueba.ts` son ayudas de las pruebas: un lienzo que apunta lo que
  se dibuja, un `AudioContext` con el reloj a mano y un backend simulado.

## Bloque 3. Exportación

### 3A. Exportación con WebCodecs

Leer: plan, sección 6 (bloque 3). Trabajo en: `frontend/src/exportador`.

- Worker con `OffscreenCanvas`, H.264 y Mediabunny. Vídeo todavía sin audio.
- Control de la cola del codificador, cancelación, 720p y 1080p a 30 y 60 fps.
- Detección de la compatibilidad con H.264.
- Forma de entregar el vídeo al backend sin Base64. El servidor solo admite hoy
  lectura: la escritura necesita la misma clave y comprobación de `Host`.

**Terminada si:** un vídeo corto tiene el número exacto de fotogramas y cancelar
no deja restos. Si Chromium no trae H.264 en remoto, se dice y se prueba en Actions.

**Medida:** Chromium trae H.264 en remoto y en GitHub Actions, en Linux y en
Windows. Un vídeo de 3,01 s tiene los fotogramas y los tiempos exactos en los cuatro
formatos, y cancelar con parte del vídeo ya en el disco no deja nada. La demostración
(40,4 s de vídeo) tiene 2425 fotogramas a 1080p60 y tarda unos 15 s en Linux sin GPU; en
WebView2, en Actions, tiene 1213 a 720p30 y tarda unos 4 s. Falta probarla en un
Windows 11 real, con tarjeta gráfica, y con vídeos largos (fase 3D).

Para las fases siguientes:

- La función es `exportarVideo`, en `frontend/src/exportador/exportar.ts`. Recibe
  `escena`, `anticipacion`, `formato`, `senal` (un `AbortSignal`) y `alAvanzar`, y
  devuelve `{ id, fotogramas, tamano }`. Todavía no la llama ninguna pantalla.
- Si falla lanza `ErrorPuente`, que `comoErrorApi` ya sabe leer. Si se cancela lanza
  `senal.reason`: no hay que mostrarlo como un error. En los dos casos ya ha borrado
  lo recibido.
- En el backend, `Medios.completar_recepcion(id, tamano)` devuelve la ruta del MP4 sin
  audio, o un error si no ha llegado entero. Desde ese momento lo borra quien lo usa:
  conviene moverlo a la carpeta del trabajo, que se borra sola.
- **El vídeo empieza en `t = -anticipacion`, así que el audio se retrasa exactamente
  esa anticipación**, en segundos, con el mismo valor que se pasó a `exportarVideo`.
  Los ajustes pueden cambiar mientras se exporta. `ajustes.latencia` no se aplica.
- El vídeo tiene `floor((duracion + anticipacion) * fps) + 1` fotogramas y dura
  `fotogramas / fps`: hasta un fotograma más que el audio retrasado. No debe recortarse
  al unirlo (cuidado con `-shortest`).
- El MP4 lleva el índice al final. Al unir, copiar el vídeo sin recodificarlo y añadir
  `-movflags +faststart`.
- Chromium codifica con el rango de color completo (`yuvj420p`, bt709) y lo indica en el
  archivo. La 3C debe comparar sus colores con estos.
- `contarFotogramas` e `instanteDelFotograma`, en `formato.ts`, sirven también para el
  plan B. `admiteH264(formato)` dice si hace falta. Si no hay H.264, `exportarVideo`
  falla con el código `h264_no_disponible`.
- La cola del codificador es propia (`codificador.ts`) y no la de Mediabunny, que se
  queda esperando para siempre si el codificador falla con la cola llena.
- `herramientas/exportacion.py` exporta la demostración en la ventana de escritorio o,
  con `--navegador`, en Chrome o Edge. Las pruebas usan sus funciones.

### 3B. Audio, unión y archivo final

Trabajo en: `backend/tubos/exportacion`, `frontend/src/ui`.

- Audio AAC y unión con FFmpeg como trabajo cancelable.
- Archivo con otro nombre hasta terminar y pantalla de exportación.

**Terminada si:** se exporta la demostración completa con audio, y un fallo o
una cancelación no dejan un MP4 a medias.

### 3C. Plan B con FFmpeg

Trabajo en: `frontend/src/exportador`, `backend/tubos/exportacion`.

- Fotogramas enviados a FFmpeg con x264, y paso automático si falta H.264.

**Terminada si:** las dos vías dan la misma duración y número de fotogramas.

### 3D. Verificador y medidas

Trabajo en: `herramientas/verificar_sincronia.py`.

- Desfase inicial, final y máximo, y deriva, medidos en el MP4.

**Terminada si:** un vídeo de 5 minutos a 1080p60 cumple los 16,7 ms sin deriva
por ambas vías. Informar del tiempo de exportación y del pico de memoria.

## Bloque 4. Transporte

### 4A. Importar y decodificar

Leer: plan, sección 6 (bloque 4). Trabajo en: `backend/tubos/audio`.

- Elegir MP3, WAV, FLAC u OGG y decodificar una sola vez a WAV canónico.

**Terminada si:** los cuatro formatos se importan, el original conserva su
SHA-256 y un archivo dañado da un error claro.

### 4B. Transporte y caché

Trabajo en: `backend/tubos/audio`.

- Variantes R2, R3 y R3 con formantes. Caché por contenido, semitonos y variante.

**Terminada si:** duración a menos de 10 ms, dos canales y error menor de 5 cents.

### 4C. Pantalla de transporte

Trabajo en: `frontend/src/ui`, `estado` y `audio`.

- Comparar original y resultado, restaurar y exportar el audio.

**Terminada si:** el flujo completo funciona y el autor aprueba la calidad de oído.

## Bloque 5. Instalador

### 5A. Paquete con PyInstaller

Leer: plan, sección 6 (bloque 5). Trabajo en: `instalador`.

- Modo onedir con interfaz, FFmpeg, Rubber Band y licencias.
- Mensaje claro si falta WebView2.

**Terminada si:** Actions arranca el paquete con `--comprobar-arranque`.

### 5B. MSI

Trabajo en: `instalador`, `docs/PRUEBAS_MANUALES.md`.

- MSI por usuario con WiX 5.0.2, acceso directo, actualización y desinstalación.
- MSI como artefacto de Actions y guía de pruebas manuales.

**Terminada si:** Actions instala, arranca y desinstala sin restos, y el autor lo
confirma en un Windows sin Python ni Node.
