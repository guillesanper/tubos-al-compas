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
| 3A | Exportación con WebCodecs | Hecha y aprobada |
| 3B | Audio, unión y archivo final | Hecha y aprobada |
| 3C | Plan B con FFmpeg | Hecha y aprobada |
| 3D | Verificador y medidas de 5 minutos | Hecha y aprobada |
| 4A | Importar y decodificar | Hecha y aprobada |
| 4B | Transporte y caché | Hecha, pendiente de que el autor la apruebe |
| 4C | Pantalla de transporte | Hecha, pendiente de que el autor la apruebe |
| 5A | Paquete con PyInstaller | Hecha, pendiente de que el autor la apruebe |
| 5B | MSI | Hecha, pendiente de que el autor la apruebe |
| V1 | Tubos más bonitos, en la sección 9 del [plan](PLAN_FASE_0.md) | Hecha y aprobada |
| 6A | Tu canción en la vista previa y en el vídeo | Hecha y aprobada |
| 6B | Tempo, compás y compás 1 | Hecha y aprobada |
| 7A | Piano roll | Hecha y aprobada |
| 7B | Piano y escucha | Hecha y aprobada |
| 7C | Guardar y abrir proyectos | Hecha y aprobada |
| 7D | Notas sin tubo | Hecha y aprobada |
| 8A | Grabar tocando con las teclas | Hecha y aprobada |
| 8B | Importar y exportar MIDI | Hecha y aprobada |
| 9 | Imagen de fondo | Hecha y aprobada |
| 10 | Pruebas en Windows, guía y MSI | Construida. Falta que el autor haga un vídeo suyo |
| 11 | Detectar el tempo al abrir la canción | Hecha, pendiente de que el autor la apruebe |

Las fases de la 6A a la 10 están en el [plan de la fase 1](PLAN_FASE_1.md), con lo que incluye cada una y
cuándo está terminada.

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
dibujo terminado. Falta medir en Windows con WebView2. Con los tubos de V1 son 5,8 y 9,6 ms.

Para las fases siguientes:

- La anticipación y el fondo llegan en el cuarto argumento: `dibujar(contexto, escena, t,
  { anticipacion, fondo })`. Es obligatorio, para que la vista previa y el vídeo no usen
  valores distintos sin querer. El valor de partida está en `AJUSTES_INICIALES`:
  2 segundos y fondo oscuro. Los colores de cada fondo están en `temas.ts`.
- Lo que no depende de `t` (fondo, tubos y bloques) se dibuja una vez en `piezas.ts` y luego se copia.
  Todo lo que influya en esas piezas tiene que estar en su clave, o saldría una imagen antigua.
- `herramientas/verificar_sincronia.py` mira los tubos entre la boca y el nombre: si cambia
  `disposicion.ts`, hay que cambiar también su franja.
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
- El audio sonaba un tono por encima de los golpes a propósito. Desde la 7A suenan igual.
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
  devuelve `{ id, fotogramas, tamano }`.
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

**Medida:** la demostración a 1080p60 conserva sus 2425 fotogramas y sus tiempos exactos,
lleva las dos pistas y el primer golpe suena en 2,000 s, igual que la anticipación. Unir
el audio tarda unos 2 s en Linux. Actions exporta también la demostración completa en
Windows, con WebView2, a 720p30. Cancelar en cualquiera de las dos partes, cerrar durante
la unión o que falle FFmpeg no deja restos ni toca el archivo anterior. Falta probar en un
Windows real el diálogo para guardar, que ninguna prueba automática abre.

Para las fases siguientes:

- El orden está en `exportar`, en `frontend/src/estado/exportacion.ts`: `elegir_destino`,
  `exportarVideo` y `unir_video`. El plan B sustituye solo al segundo paso. Si entrega
  también `{ id, fotogramas, tamano }`, no hay que tocar ni la unión ni el resto.
- `unir_video` (en `api/puente.py`) espera el identificador de una recepción con un MP4 de
  H.264. Lo primero que hace el trabajo es moverlo a su carpeta. Si el plan B crea el MP4
  en el backend, tendrá que dejarlo en una recepción o ampliar esa función.
- La unión copia la primera pista de vídeo sin mirarla: los fotogramas, los tiempos y los
  colores tienen que venir ya bien. El audio pasa a AAC estéreo de 192 kb/s y 48 kHz, y el
  retraso es silencio grabado, contado en muestras.
- **No codificar el audio en un solo canal a 192 kb/s:** FFmpeg 9.1, el de Windows, se
  bloquea para siempre con un silencio. La 6.1 de Linux no, así que solo se ve en Actions.
- Hoy, si `admiteH264` dice que no, `PanelExportacion.tsx` muestra `SIN_H264` y desactiva
  el botón. Con el plan B esos formatos deben poder exportarse. `admitidos`, en el estado,
  dice cuáles van por WebCodecs. Falta decidir qué hacer si H.264 falla a medias.
- Cancelar es activar la señal que recibe `exportarVideo`. El plan B debe aceptar la
  misma y lanzar `senal.reason`, sin dejar nada en el servidor.
- Un trabajo se ejecuta aunque se cancele antes de empezar, para que recoja sus archivos.
  Debe llamar pronto a `contexto.avanzar`, que es donde se entera.
- `contexto.ejecutar` no deja escribir en la entrada del programa: cierra `stdin`. Para
  enviar fotogramas a FFmpeg hay que ampliar `procesos.py` o usar archivos.
- Mientras se une, en la carpeta elegida hay un `.tubos-*.parcial`. Solo puede quedar ahí
  si el equipo se apaga o el proceso se termina a la fuerza.
- En `herramientas/exportacion.py`, `unir` y `medir_retraso` sirven para comparar las dos
  vías. La demostración empieza con un golpe en `t = 0`.

### 3C. Plan B con FFmpeg

Trabajo en: `frontend/src/exportador`, `backend/tubos/exportacion`.

- Fotogramas enviados a FFmpeg con x264, y paso automático si falta H.264.

**Terminada si:** las dos vías dan la misma duración y número de fotogramas.

**Medida:** la demostración completa, con audio, da por las dos vías los mismos fotogramas,
tiempos y duración, y el primer golpe suena en 2,000 s. En Linux, sin GPU y con 4 núcleos,
crear la imagen a 1080p60 (2425 fotogramas) tarda unos 14 s con WebCodecs y unos 50 s con
FFmpeg. En WebView2, en Actions, la demostración a 720p30 (1213 fotogramas) tarda unos 4 s y
35 s. Los colores llevan las mismas etiquetas (`yuvj420p`, `pc`, `bt709`,
`iec61966-2-1`) y se diferencian de media en un nivel de 255 o menos. Cancelar, cerrar o que
falle FFmpeg no deja restos. Falta probarla en un Windows 11 real y con vídeos largos (3D).

Para las fases siguientes:

- `exportarVideo` elige la vía. Usa WebCodecs si `admiteH264` dice que sí y, si no, FFmpeg.
  **Si H.264 falla a medias, borra lo hecho y empieza de nuevo con FFmpeg**, sin preguntar.
  Un fallo del envío, como un disco lleno, no cambia de vía: se repetiría. `alElegirVia`
  avisa de la vía, y dos veces si ha cambiado. La pantalla lo dice durante la exportación.
- Las dos vías dibujan con `dibujarFotogramas`, en `fotogramas.ts`. El plan B convierte cada
  fotograma a YUV 4:2:0 en el worker (`yuv.ts`): ocupa 3 MB en vez de 8 a 1080p. En
  Linux, de los 20 ms de cada fotograma, unos 14 son dibujarlo, leerlo y convertirlo, y el
  resto, esperar al envío y a FFmpeg.
- `codificar_video`, en `api/puente.py`, inicia el trabajo y devuelve la dirección en la que
  espera los fotogramas, enteros y en orden. El servidor los pasa a la entrada de FFmpeg sin
  guardarlos (`servidor/entradas.py`) y no responde hasta que los ha leído: eso frena al
  dibujo. Hay dos fotogramas en espera como mucho.
- El vídeo terminado queda en una recepción normal, así que la unión no distingue la vía.
- x264 usa `veryfast`, CRF 18 y ningún fotograma B, para que el archivo empiece en cero sin
  correcciones. El archivo ocupa menos que el de WebCodecs.
- Para medir por la segunda vía: `exportar(..., sin_webcodecs=True)` o
  `herramientas/exportacion.py --ffmpeg`. El informe trae `vias` y `segundos`. La página
  llama al `Puente` de verdad: por pywebview en la ventana y por HTTP en un navegador.
- **No medir tiempos con Playwright:** copia el cuerpo de cada petición, y el plan B va siete
  veces más lento.
- Memoria del plan B a 1080p60, solo como orientación: unos 85 MB Python, 280 MB FFmpeg y
  490 MB el proceso de la página, este último medido con Playwright. Para el pico hay que
  sumar los procesos hijos.
- En Actions, en Windows, el plan B tardaba unos 29 ms por fotograma a 720p, más que en Linux a
  1080p (20 ms). Era el envío, no el equipo. Se corrigió en la 3D.
- `exportar` tiene un límite de 120 s por omisión. Un vídeo de 5 minutos a 1080p60 son unos
  18 000 fotogramas: con FFmpeg, a este ritmo, más de 6 minutos.

### 3D. Verificador y medidas

Trabajo en: `herramientas/verificar_sincronia.py`.

- Desfase inicial, final y máximo, y deriva, medidos en el MP4.

**Terminada si:** un vídeo de 5 minutos a 1080p60 cumple los 16,7 ms sin deriva
por ambas vías. Informar del tiempo de exportación y del pico de memoria.

**Medida:** se cumple por las dos vías, en Linux y en WebView2 en Actions. El vídeo dura 303 s
y tiene 18 181 fotogramas, con los tiempos exactos. Se miden 264 golpes a lo largo de 300 s y
los desfases salen iguales en los cuatro casos: inicial 0,0 ms, final 12,6 ms, máximo 16,3 ms
y deriva de -0,1 ms, que no se distingue del redondeo (margen de 3,0 ms).

| 1080p60, 5 minutos | Crear el vídeo | Por fotograma | Unir el audio | Pico de memoria |
|---|---|---|---|---|
| Linux, WebCodecs | 124 s | 6,8 ms | 11 s | 567 MB |
| Linux, FFmpeg | 412 s | 22,7 ms | 10 s | 867 MB |
| Windows en Actions, WebCodecs | 111 s | 6,1 ms | 4 s | 477 MB |
| Windows en Actions, FFmpeg | 273 s | 15,0 ms | 3 s | 594 MB |

El pico suma todos los procesos y es el de crear el vídeo; unir el audio no pasa de 120 MB.
En Linux es PSS y en Windows, USS, que no cuenta lo compartido: no se comparan entre sí. Ningún
equipo tenía tarjeta gráfica y los de Actions varían de una vez a otra: el plan B en Windows ha
dado entre 15 y 24 ms por fotograma. Falta medirlo en un Windows 11 real.

La medida encontró dos fallos, ya corregidos:

- **Golpes un fotograma tarde.** Si un golpe caía justo en un fotograma, a veces se veía en el
  siguiente, porque `n / fps - anticipacion` daba una pizca menos que su instante. Pasaba en
  14 de los 62 golpes de la demostración. `instanteDelFotograma` lleva ahora una tolerancia.
- **WebView2 copiaba a la aplicación cada fotograma del plan B.** Con 20 s de canción a
  1080p60, `python.exe` llegaba a 4,3 GB y cada fotograma tardaba 61 ms; ahora son 80 MB y 24 ms.
  Lo causaba un aviso de pywebview que aquí no se usa. Lo quita `backend/tubos/webview2.py`, que
  cambia una función interna de pywebview: **hay que revisarlo al actualizarlo**. Si deja de
  funcionar, falla en Actions la medida corta con FFmpeg, que tiene un límite de 2000 MB.

Cómo se mide:

- El verificador decodifica la imagen y el sonido y busca los golpes en cada uno, sin la
  escena. En la imagen, el cambio brusco de color de un tubo. En el sonido, la forma del
  impacto, que localiza con un error de 0,01 ms aunque el audio esté en AAC.
- **Redondeo:** un golpe se ve en el primer fotograma que no es anterior a él. Un vídeo
  perfecto tiene desfases de 0 a 16,7 ms, según dónde caiga cada golpe, y nunca antes del
  sonido. No se descuenta nada: el máximo se compara tal cual con un fotograma.
- La deriva es la pendiente de los desfases por la duración. Es apreciable si pasa de tres veces
  su error típico, que sale del redondeo, y de 1 ms.
- Solo se miden los golpes a medio segundo o más de los demás. Un destello sin su sonido
  también es un fallo. Las pruebas lo comprueban con un retraso de 100 ms, antes y después, y
  con una deriva del 0,5 %.
- La medida larga no va en cada envío: son hasta 10 minutos por vía. Es el flujo «Medida de 5
  minutos», que se inicia a mano en Actions. En cada envío se hace una de 20 s en WebView2.

Para las fases siguientes:

- **El verificador solo sirve con el sonido sintetizado de la aplicación.** Con una canción
  importada no encuentra los golpes.
- `crear_cancion(segundos)`, en `herramientas/escena_larga.py`, da una escena y su WAV de la
  duración que se pida. Sirve para probar la importación de archivos largos sin subir canciones:
  FFmpeg lo convierte a MP3, FLAC u OGG en la propia prueba.
- El audio importado sustituye al de la demostración como `Cancion.audio`, y la unión lo lee
  con FFmpeg: lo pasa a 48 kHz y estéreo. El instante 0 del WAV canónico tiene que ser el
  instante 0 de la escena. MP3 y OGG pueden traer un relleno al principio: hay que comprobar que
  la decodificación no añade ni quita muestras con la 6.1 y con la 9.1.
- `ejecutar_ffmpeg` y `orden_ffmpeg`, en `exportacion/ffmpeg.py`, ya dan el progreso, la
  cancelación y el motivo de un fallo. Sirven también para decodificar.
- El archivo elegido se abre desde Python con su ruta. No hay que enviarlo desde la interfaz.
- `MedidorMemoria`, en `herramientas/memoria.py`, mide el pico de cualquier operación.

## Bloque 4. Transporte

### 4A. Importar y decodificar

Leer: plan, sección 6 (bloque 4). Trabajo en: `backend/tubos/audio`.

- Elegir MP3, WAV, FLAC u OGG y decodificar una sola vez a WAV canónico.

**Terminada si:** los cuatro formatos se importan, el original conserva su
SHA-256 y un archivo dañado da un error claro.

**Medida:** se cumple en los cuatro formatos, con FFmpeg 6.1 (Linux) y 9.1 (Windows, en
Actions). Se comprueba con un barrido distinto en cada canal, a 44,1 y 48 kHz, en mono y estéreo.

| Formato | Muestras de más o de menos | Desfase al principio y al final |
|---|---|---|
| WAV, FLAC | 0 | 0 |
| MP3 con etiqueta de LAME | 0 | 0 |
| OGG (Vorbis y Opus) | 0 | 0 |
| MP3 sin etiqueta | 1105 al principio (23 ms) y hasta una trama al final | 1105 |

Al pasar de 44,1 a 48 kHz, la duración se redondea a la muestra siguiente. Las dos versiones de
FFmpeg decodifican igual. En los MP3 sin etiqueta, el relleno está en el archivo y nada dice
cuánto es: se conserva. No desincroniza nada, porque todo usa el mismo WAV.

Una canción de una hora tarda de 4 a 16 s en Linux, con un pico de 102 MB, igual que una de 10
minutos. En Windows, 10 minutos en MP3 u OGG tardan 1 s, con un pico de 51 MB; con WAV y FLAC
acaba antes de la primera lectura de memoria.

Lo que se decidió:

- **WAV canónico:** 48 kHz, dos canales y 16 bits. Un archivo mono se copia igual en los dos
  canales: con `-ac 2`, FFmpeg lo bajaría 3 dB. La unión del vídeo sí usa `-ac 2`. Desde la
  fase 6A la demostración también tiene dos canales, así que ya no se exporta 3 dB más baja.
- **FFmpeg no avisa de los daños:** con un archivo cortado termina sin error y deja una canción
  más corta. Por eso `audio/formatos` lee antes el archivo, y en MP3 y FLAC se compara además la
  duración obtenida con la que declara. Un archivo incompleto se rechaza, no se importa a medias.
- **Lo que no se puede detectar:** un WAV con ruido en medio, porque el formato no lleva
  comprobación; un MP3 con bytes cambiados dentro de una trama; y un MP3 sin etiqueta cortado
  justo entre dos tramas.
- Manda el contenido, no la extensión. En OGG se admiten Vorbis y Opus.
- FFmpeg 9.1 anota mal el relleno al **crear** MP3 de 24 kHz o menos: 47 muestras en vez de 576.
  El archivo se importa con 529 muestras de más. No afecta a 32, 44,1 ni 48 kHz.
- En la interfaz solo hay un panel, «Tu canción»: elegir, progreso, cancelar y un reproductor del
  navegador para oírla. Es provisional: lo sustituye la 4C.

Para las fases siguientes:

- `importar_cancion()` abre el diálogo e inicia el trabajo. Su resultado es un `AudioImportado`:
  nombre, dirección del WAV canónico, duración y `sha256` del **original**.
- `medios.buscar(audio)` da la ruta del WAV canónico. Es la entrada de Rubber Band, siempre: no se
  transporta un resultado ya transportado.
- Ese `sha256` sirve de clave de la caché, junto con los semitonos y la variante. El WAV canónico
  se puede volver a crear, pero si la caché dura más que la sesión hay que tener en cuenta que
  otra versión de FFmpeg o de Rubber Band puede dar un resultado algo distinto.
- `medios.publicar` mueve el archivo a la carpeta de la sesión, que se borra al cerrar. Los WAV de
  las canciones anteriores se quedan ahí hasta entonces: unos 11,5 MB por minuto. La caché tendrá
  que decidir cuándo borrarlos.
- `ejecutar_ffmpeg` solo sirve para FFmpeg. Para Rubber Band está `contexto.ejecutar`, que ya
  cancela y da el error. Falta ver cómo escribe su progreso, con la 3.3 (Linux) y la 4.0 (Windows).
- Con el WAV canónico, Rubber Band 3.3 conserva los dos canales, los 16 bits y el número exacto de
  muestras con `-2`, `-3` y `-3 -F`. Es una sola prueba en Linux: falta la 4.0 y medir los cents.
- `pruebas/test_importacion.py` tiene el barrido y la medida del desfase, que también sirven aquí
  para ver si el transporte retrasa el sonido.
- `Cancion` sigue siendo la escena con su audio. Una canción importada aún no tiene escena.

### 4B. Transporte y caché

Trabajo en: `backend/tubos/audio`.

- Variantes R2, R3 y R3 con formantes. Caché por contenido, semitonos y variante.

**Terminada si:** duración a menos de 10 ms, dos canales y error menor de 5 cents.

**Medidas**, con la 3.3 en Linux y la 4.0 en Windows:

| Criterio | R2 (rápida) | R3 (fina) | R3 con formantes |
|---|---|---|---|
| Diferencia de duración, de −12 a +12 | 0 muestras | 0 muestras | 0 muestras |
| Error de afinación máximo, de −12 a +12 | 0,15 cents | 0,15 cents | 0,15 cents |
| Desfase de un golpe hasta ±2 semitonos | 3 ms | 0,5 ms | 0,6 ms |
| Tiempo por minuto de canción en Linux | 1,3 a 1,5 s | 4,2 a 5,6 s | 4,6 a 6 s |
| Tiempo por minuto de canción en Windows (Actions) | 1,8 a 2 s | 7,6 a 8,8 s | 8,7 a 10,4 s |
| Memoria en Windows, 10 minutos | 62 MB | 56 MB | 54 MB |

Los dos canales no se mezclan ni se cambian: si uno está en silencio, sale en silencio. En una canción
de una hora (Linux) no hay muestras de más ni deriva, y la memoria no pasa de 125 MB. El desfase es
igual al principio y al final. El original conserva su SHA-256.

**Con R2 el desfase crece con el salto:** 8 ms a −5, unos −11 ms a +12 y 24 ms a −12. A partir de −10
pasa de un fotograma a 60 por segundo. Es del propio motor. R3 no llega a 4 ms en ningún tono.

Lo que se decidió:

- **La caché dura lo que la sesión.** Está en su carpeta temporal, junto a los WAV canónicos, y se
  borra al cerrar. Así no depende de la versión de los programas ni deja nada al desinstalar. A
  cambio, al volver a abrir la aplicación hay que transportar otra vez.
- **Ocupa hasta 1 GB**, contando canciones y transportes: unos 87 minutos de audio. Al pasar, se
  borra lo que hace más tiempo que no se usa. Nunca se borra lo que está leyendo un trabajo, ni la
  última canción ni el último transporte, aunque ellos solos pasen del límite. De esto se encarga
  `AlmacenAudio`, en `backend/tubos/audio/almacen.py`.
- **Un resultado entra en la caché cuando ya está comprobado.** Rubber Band no mira si ha podido
  escribir: con el disco lleno termina sin error. Por eso se comprueban el formato, la duración y el
  tamaño. Al recuperarlo se compara su SHA-256 y, si no coincide, se crea otra vez.
- **Dos peticiones iguales a la vez** se calculan una sola vez. Si la primera se cancela, sigue la
  segunda.
- **Con 0 semitonos no se usa Rubber Band:** el resultado es el propio WAV canónico.
- Se admiten de −12 a 12 semitonos, enteros.
- **Volumen:** al cambiar el tono crecen los picos. Rubber Band solo baja el volumen 2,5 dB y lo que
  sobra lo recorta sin avisar, y se oía distorsionado. Ahora trabaja con una copia de 32 bits con 18 dB
  de margen, y al final se baja el volumen de toda la canción, lo justo y solo si hace falta. Por eso
  una canción muy fuerte puede quedar algo más baja.
- **Sonidos muy cortos:** R3 no devuelve nada con pocas muestras. Se rellenan con silencio hasta un
  segundo y después se recorta. Funciona desde una sola muestra.
- El límite es de 3 horas por canción.
- Rubber Band recibe rutas relativas. Abre los archivos con funciones que en Windows no entienden
  todas las letras, y la ruta contiene el nombre del usuario.
- El progreso es igual en la 3.3 y en la 4.0: su programa es el mismo salvo el año del aviso de
  derechos. Escribe «Pass 1» y «Pass 2», cada uno con su porcentaje.

Para las fases siguientes:

- `transportar_cancion(audio, semitonos, variante)` inicia el trabajo. `audio` es la dirección que
  dio la importación: con la de un transporte da un error. El resultado es un `AudioTransportado`.
- Para leer un audio desde un trabajo, `almacen.usar(direccion)`: mientras dura, no se borra.
- Desde la fase 6A, la demostración también pasa por el almacén.

Probado también: disco lleno de verdad en cada paso (Linux), carpeta de solo lectura, cancelar a
medias, dos peticiones iguales a la vez, archivos de la caché a medias, dañados o borrados, llegar al
límite sin borrar lo que se usa, y rutas con espacios, tildes, cirílico y japonés.

Sin probar: canciones reales y la calidad de oído. Un usuario de Windows con letras fuera del alfabeto
latino.

### 4C. Pantalla de transporte

Trabajo en: `frontend/src/ui`, `estado` y `audio`.

- Comparar original y resultado, restaurar y exportar el audio.

**Terminada si:** el flujo completo funciona y el autor aprueba la calidad de oído.

**Comprobado:** `pruebas/test_pantalla.py` maneja la pantalla en un navegador con el backend real, en
Chrome en Linux y en Edge en Windows. Los diálogos del sistema están simulados; los de Windows los usa
`herramientas/recorrido.py` con la aplicación empaquetada.

- El flujo completo, con errores y cancelaciones en cada paso, pulsaciones repetidas, cambio de canción
  a mitad y diálogos cerrados sin elegir.
- **Al comparar no salta:** 0 muestras de diferencia en 8 cambios.
- El audio guardado es igual, byte a byte, al que se oye. Si falla el guardado, el archivo anterior
  sigue entero.
- Se puede usar solo con el teclado y en la ventana más pequeña, de 960×640.
- La demostración y la exportación del vídeo siguen funcionando.

Lo que se decidió:

- El panel sigue llamándose «Tu canción» y sustituye al provisional. Los motores se ofrecen por lo
  que hacen: «Fina» (R3), «Fina, conservando el timbre» (R3 con formantes) y «Rápida» (R2). Al
  abrir la aplicación está elegida la fina.
- **Comparar:** las dos versiones están en memoria y comparten el reloj del `AudioContext`. La nueva
  entra en la muestra que toca y se cruzan durante 10 ms. Cambia 50 ms después de pulsar. Cada
  versión ocupa unos 23 MB por minuto, así que una canción de una hora puede no caber.
- **Guardar** crea un WAV idéntico al que se oye, con el tono en el nombre: «Canción (+2).wav». No
  hay MP3: tendría pérdida de calidad y no se ha pedido. Solo se guarda la versión transportada.
- `Destinos` recuerda una carpeta para los vídeos y otra para el audio, y el destino elegido para uno
  no sirve para el otro. La escritura con otro nombre hasta el final está ahora en
  `exportacion/parcial.py`, y la usan el vídeo y el audio.
- Si se abre otra canción y falla, se conserva la anterior con su resultado.
- Solo suena un reproductor a la vez: al empezar uno se pausa el otro.

Para las fases siguientes:

- Lo que se ve está en `usarTransporte`, en `frontend/src/estado/transporte.ts`, y el guardado en
  `usarGuardado`. La canción importada sigue sin escena y no llega a la animación ni al vídeo.
- `elegir_destino_audio(titulo)` y `guardar_audio(audio, destino)` son las funciones nuevas del
  puente. Por él solo van direcciones e identificadores.

Sin probar: la calidad de oído, que tiene que aprobar el autor, y la comparación con altavoces. Con una
pantalla de 1080p al 150 % la ventana inicial, de 1280×800, no cabe entera: hay que ver cómo queda en
el equipo del autor.

## Bloque 5. Instalador

### 5A. Paquete con PyInstaller

Leer: plan, sección 6 (bloque 5). Trabajo en: `instalador`.

- Modo onedir con interfaz, FFmpeg, Rubber Band y licencias.
- Mensaje claro si falta WebView2.

**Terminada si:** Actions arranca el paquete con `--comprobar-arranque`.

**Comprobado en Actions**, con la aplicación empaquetada en `C:\Programas de José\Tubos al compás` y sin
Python, Node ni los programas externos en el PATH
([ejecución](https://github.com/guillesanper/tubos-al-compas/actions/runs/51761172930)):

- `herramientas/recorrido.py` importa un MP3, lo transporta con las tres calidades, lo compara, guarda
  el audio y exporta un vídeo, con los diálogos de Windows y en una carpeta con espacios y tildes. Usa
  sus propios FFmpeg y Rubber Band. Al cerrarla a mitad de un transporte no quedan procesos ni
  temporales.
- `herramientas/averias.py` lee los avisos que salen sin consola: si falta WebView2 (simulado en el
  registro de Windows), si falta la interfaz y si no se puede escribir en la carpeta de datos.
- Ocupa 168 MB, casi todos de FFmpeg.

Lo que se decidió:

- `--comprobar-arranque` comprueba ahora también que FFmpeg y Rubber Band se ejecutan.
- **Sin consola,** `sys.stdout` y `sys.stderr` pasan a ser un archivo que descarta lo que recibe.
  Los fallos se anotan en `%LOCALAPPDATA%\TubosAlCompas\tubos.log`, que se vacía al pasar de 1 MB, y
  los que impiden arrancar se muestran en un cuadro de Windows. Con `--comprobar-arranque` no se
  muestra, porque nadie lo cerraría: queda el código de salida.
- **WebView2** se busca en el registro de Windows antes de abrir la ventana. Si falta, el aviso
  ofrece descargarlo de Microsoft. Sin esta comprobación, pywebview usaría el motor de Internet
  Explorer y la ventana saldría en blanco.
- **FFprobe no va en el paquete:** solo lo usan las pruebas y las herramientas.
- La versión instalada solo usa sus propios programas, nunca los del PATH.
- **Licencias:** están en la carpeta `licencias`, con un `LEEME.txt` que dice de dónde sale cada
  componente. `instalador/licencias.py` falla si alguno no tiene texto. `sndfile.dll` lleva dentro
  LAME, mpg123, FLAC, Ogg, Vorbis y Opus, y sus licencias también están. Las de lo que incorpora
  Python (Expat, zlib y otras) se añaden aparte, porque su `LICENSE.txt` no las trae.
- **Las herramientas de desarrollo no entran:** `ajenos()` las excluye todas. NumPy arrastraba psutil.

Para las fases siguientes:

- `instalador/compilar.ps1` deja el paquete en `build\paquete\TubosAlCompas`, y
  `instalador/comprobar.ps1` arranca cualquier copia y muestra su registro.
- Una dependencia nueva de Python (en `dependencies`) o de la interfaz entra sola en el paquete y en las licencias. Un
  programa externo nuevo hay que añadirlo en `instalador/tubos.spec`.
- El ejecutable tiene el icono de PyInstaller. Falta uno propio.

Sin probar: un Windows 11 de verdad, sin Python ni Node. Actions usa Windows Server 2025, y ahí WebView2
está instalado: su falta se simula.

### 5B. MSI

Trabajo en: `instalador`, `docs/PRUEBAS_MANUALES.md`.

- MSI por usuario con WiX 5.0.2, acceso directo, actualización y desinstalación.
- MSI como artefacto de Actions y guía de pruebas manuales.

**Terminada si:** Actions instala, arranca y desinstala sin restos, y el autor lo
confirma en un Windows sin Python ni Node.

**Comprobado en Actions** (`herramientas/instalacion.py`,
[ejecución](https://github.com/guillesanper/tubos-al-compas/actions/runs/51764732560)), con dos versiones
de verdad, 0.1.0 y 0.1.1, y un usuario nuevo, «José Ñandú», sin permisos de administrador:

- Instala sin pedir permisos, se abre desde el acceso directo y hace el recorrido completo de la 5A.
- Al actualizar solo queda la nueva, sin archivos de la anterior, y se conserva el registro de fallos.
  Volver a una versión más antigua se rechaza y la instalada sigue funcionando. Instalar otra vez la
  misma también funciona.
- Al desinstalar no queda ningún archivo, acceso directo, clave del registro de Windows ni temporal.
- **Con la aplicación abierta,** Windows pregunta si la cierra. Al aceptar, la cierra, y actualiza o
  desinstala igual de limpio.
- El MSI ocupa 52 MB.

Actions usa Windows Server, donde solo un administrador puede instalar un MSI. En la prueba se cambia
ese valor para que haga lo mismo que Windows 11.

Lo que se decidió:

- Se instala en `%LOCALAPPDATA%\Programs\TubosAlCompas`, con un acceso directo en el menú Inicio y
  ninguno en el escritorio.
- **Datos al desinstalar:** se borran los temporales, donde está la caché, y el registro de fallos.
  Lo hace la aplicación con `--borrar-datos`, que llama el desinstalador. Al actualizar se conservan.
  Si algún día se guarda ahí trabajo del usuario, no se borra: solo se quita lo que conoce.
- El `UpgradeCode` está en `instalador/Package.wxs` y en [DESARROLLO.md](DESARROLLO.md). Una prueba
  avisa si cambia.
- Instalar otra vez la misma versión sustituye la anterior, para probar cada compilación. Una versión
  más antigua se rechaza.
- El instalador no tiene pantallas: muestra una barra y se cierra.
- WiX se descarga en `build` al crear el MSI. No va en la aplicación.
- El MSI es el artefacto `TubosAlCompas-msi` de cada ejecución y se guarda 30 días.

Para las fases siguientes:

- `instalador/comprobar-msi.ps1` instala y desinstala de verdad: en un equipo con la aplicación
  instalada, la quitaría.
- Al cerrar la ventana en cuanto carga, como en la comprobación, pywebview puede anotar en el registro
  un `ObjectDisposedException`. No afecta al resultado.

Sin probar: un Windows 11 de verdad, el doble clic en el MSI, el aviso de SmartScreen y un equipo sin
WebView2. Falta la confirmación del autor, con la [guía](PRUEBAS_MANUALES.md).

## Fase 1

### 6A. Tu canción en la vista previa y en el vídeo

Hay una sola canción abierta, propia o la demostración, con un solo reproductor. Se ve en la vista
previa, con su título, y se exporta. Todavía no tiene notas ni líneas de pulso.

**Medida, en Linux:** una canción en WAV, MP3, FLAC y OGG se exporta por las dos vías, original y
transportada, y el vídeo dura lo que el audio más la anticipación, con menos de un fotograma de
diferencia. La escena de la demostración es idéntica a la de antes. Las dos pruebas de pantalla que
fallaban a veces han pasado 50 veces seguidas.

Lo que se decidió:

- **El vídeo lleva la versión que se está oyendo.** «Escuchar» está junto al reproductor, y el panel
  de exportar dice cuál es.
- Los nombres y colores de los tubos se conservan al abrir otra canción. El título, no.
- «Notas» no tiene apartado en la pantalla hasta que haya notas, en la 7A.

Para las fases siguientes:

- `Proyecto`, en `contratos/escena.py`, es lo que devuelven `importar_cancion` y
  `preparar_demostracion`: la canción y su escena. El tempo y las notas se le añaden en 6B y 7A.
- `estado/proyecto.ts` tiene lo que está abierto; `reproduccion.ts`, la marcha y los ajustes de la
  vista; y `transporte.ts`, el tono y la versión que se oye.
- `construir_escena` recibe la `duracion` del audio, el `desplazo` y los `compases_previos` al
  compás 1. Calcularlos a partir de lo que marque el autor es de la 6B.

### 6B. Tempo, compás y compás 1

El apartado «Ritmo» enseña la forma de onda, con los compases encima. El tempo se marca a pulso o se
escribe, y se afina marcando el principio de otro compás. El metrónomo suena sobre la canción.

**Medida, en Linux:**

- Con una canción de 4 minutos a 97,3 pulsos por minuto, un tempo a mano con hasta un 1,5 % de error y
  marcas con hasta 20 ms, ningún pulso se desvía más de 19,9 ms (el límite es 30). Son 100 simulaciones
  por cada compás, y bastan 3 marcas.
- En el sonido grabado, el metrónomo se separa de la cuadrícula 0,03 ms como mucho, al principio y al
  final de la canción (el límite es 5).

Falta que el autor lo consiga con una canción suya.

Lo que se decidió:

- **Dos marcas no bastan si la segunda está lejos.** Con el tempo a mano no se sabe cuántos compases hay
  hasta ella, y contar uno de más daría un tempo falso sin avisar. `Ritmo.margen` guarda cuánto puede
  equivocarse el tempo: si una marca es dudosa se rechaza y se pide antes una más cercana.
- Una marca que daría un tempo menos exacto que el que hay también se rechaza.
- En 6/8, la pantalla cuenta pulsos de negra con puntillo. El contrato sigue en negras.
- El metrónomo solo se oye en la aplicación, no en el vídeo.

Para las fases siguientes:

- `Partitura`, en `contratos/escena.py`, tiene el ritmo y las notas. **Los ticks de sus notas se cuentan
  desde el compás 1**, y son negativos en la anacrusa: así no se mueven de compás al corregir el
  compás 1. `musica/partitura.py` los pasa a la cuadrícula, donde todos son positivos.
- `usarProyecto.ponerRitmo` pide la escena a Python. Si llegan varias respuestas, vale la del último
  cambio. Las notas de 7A pueden seguir el mismo camino.

### 7A. Piano roll

El apartado «Notas» aparece al marcar el ritmo. Se escribe con el ratón o con el teclado, y la vista
previa cambia con cada nota.

**Medida, en Linux:**

- Un vídeo a 720p60 con 16 notas escritas a mano, la mitad con el teclado: desfase máximo de 16,3 ms (el
  límite es un fotograma, 16,7) y sin deriva.
- Dibujar 1000 notas: mediana de 2,0 ms con toda la canción a la vista y de 1,8 ms con 10 segundos (el
  límite es 8). Sin GPU.
- Tras 1000 acciones al azar, deshacer hasta el principio y rehacer deja las mismas notas en cada paso.
- Cabe en la ventana de 960×640.
- En el sonido grabado, las notas se separan de su sitio en la canción 0,2 ms como mucho.

Lo que se decidió:

- **Al reproducir se oye solo la canción, solo las notas o las dos.** Lo pidió el autor, y se adelantó de
  la 7B. El vídeo lleva siempre la canción. Las notas sin tubo también suenan.
- **Las notas se guardan en el tono original de la canción** y se ven donde suenan. Al transportar, las
  notas se mueven con el audio, y `componer_escena` recibe los semitonos de la versión que se oye.
- **El audio de la demostración ya no suena un tono por encima.** Con lo anterior, sus notas no podían
  coincidir a la vez con el audio y con los tubos.
- Escribir una nota justo encima de otra igual la sustituye. Mover un grupo contra un límite lo para sin
  deformarlo.
- La rejilla empieza en negras. También hay corcheas, semicorcheas, tresillos y libre.
- De paso se corrigió un fallo de la 6B: con la onda ampliada y en pausa no se podía ver otro trozo.
- El autor pidió quitar los dos anillos del tubo de Sol. Los bloques de Sol los conservan.

Para las fases siguientes:

- `estado/notas.ts` tiene la selección, el historial y el portapapeles. **Todo cambio de notas tiene que
  pasar por `aplicar`**, para que se pueda deshacer. Las notas grabadas de 8A, también, de una vez.
- Una nota es un objeto que no cambia, y la selección es un conjunto de esos objetos. Al abrir un
  proyecto en 7C basta con dejarla vacía.
- `escenaAlDia` espera a la escena del último cambio. La exportación ya la usa.
- `audio/programador.ts` hace sonar una lista de sonidos con el reloj del audio. Lo usan el metrónomo y
  `audio/instrumento.ts`, que tiene el sonido de las notas.
- `pruebas/casos_de_ritmo.json` es la tabla con la que se comprueba que Python y la interfaz colocan los
  ticks en el mismo segundo.

### 7B. Piano y escucha

El piano de la izquierda suena al pulsarlo, y cada nota, al ponerla, elegirla o cambiarla de altura. Se
puede repetir un trozo, oír la canción al 75 y al 50 % y elegir el volumen de la canción y el de las notas.

**Medida, en Linux y en el sonido grabado:**

- Las notas se separan de su sitio en la canción 0,2 ms como mucho (el límite es 5).
- Repitiendo un trozo 52 veces, el error es de 0,18 ms en la primera vuelta y en la última.
- Las versiones lentas se desvían del tono 0,06 cents como mucho (el límite es 5).
- Preparar una canción de 4 minutos tarda 23 s al 75 % y 27 s al 50 %. La segunda vez sale de la caché.

Falta que al autor le resulte cómodo sacar una melodía.

**Un límite conocido:** al 50 %, Rubber Band adelanta un poco los golpes de la canción, y se separan de las
notas hasta 10 ms. Las notas sí están en su sitio, y a la velocidad normal no pasa.

Lo que se decidió:

- **La velocidad, el trozo que se repite y los volúmenes no cambian el vídeo.**
- La versión lenta es siempre de calidad fina: con la rápida, los golpes se adelantan 23 ms al 50 %.
- El trozo se guarda en ticks, para que siga en su compás si se corrige el ritmo. Se elige arrastrando por
  la regla o con la tecla R.
- Al cambiar de tono con la canción lenta, se oye a su velocidad hasta que está lista la nueva versión.

Para las fases siguientes:

- `audio/recorrido.ts` relaciona el reloj del audio con la canción, con su velocidad y sus vueltas. Para
  saber en 8A qué instante sonaba al pulsar una tecla hay que usar `Reproductor.posicion`, que ya lo tiene
  en cuenta.
- `tocar`, en `estado/escucha.ts`, hace sonar una nota ya. Sirve para las teclas de 8A.
- `AudioLento` es un tipo aparte de `AudioTransportado`: así la caché conserva la última de cada uno.
- Los volúmenes, la velocidad y el trozo están en `estado/escucha.ts` y `estado/ensayo.ts`. No son del
  proyecto: en 7C no hay que guardarlos.

### 7C. Guardar y abrir proyectos

Arriba hay **Nuevo** (desde la fase 11, **Nuevo proyecto**), **Abrir proyecto**, **Guardar** y **Guardar como**, y dice si hay cambios sin guardar.
Antes de quitar algo sin guardar, o de cerrar la ventana, pregunta. El proyecto es un archivo `.tubos` con la
canción original dentro: se puede llevar a otro equipo.

**Comprobada, en Linux:**

- Al abrir lo guardado, la escena es idéntica, igual que el dibujo de la vista previa y las muestras de las
  dos versiones de la canción.
- Si el guardado falla o se cancela, el archivo anterior sigue igual, byte a byte.
- La copia automática está hecha 4,4 s después del cambio (el límite es 30), y se recupera después de
  terminar el proceso a la fuerza.
- 17 formas de estropear un archivo dan un error que las explica. Ninguna escribe fuera de su carpeta.

`herramientas/recorrido.py` repite en Windows guardar, abrir, terminar a la fuerza, recuperar y cerrar con
cambios. `instalador/comprobar-msi.ps1` comprueba que al desinstalar se conserva la copia.

Lo que se decidió:

- **Se guarda:** la canción, el título, el ritmo, las notas, el tono, los nombres y colores de los tubos, la
  anticipación y el fondo. **No se guarda** la latencia, que es del equipo, ni lo que solo ayuda a escuchar.
- Se guarda el archivo original de la canción, no el audio decodificado, que ocupa unas diez veces más. Por eso
  al abrir hay que prepararla otra vez y, si estaba transportada, volver a transportarla.
- Una canción recién abierta, sin tocar nada, no cuenta como sin guardar.
- La copia automática es una carpeta por ventana en `%LOCALAPPDATA%\TubosAlCompas\copias`. Se borra al guardar,
  o al decir que no se guarda. Si se insiste en cerrar sin responder a la pregunta, se cierra y la copia queda.
- Si se abre una canción sin responder a la oferta de recuperar, la oferta sigue ahí, también la próxima vez.

Para las fases siguientes:

- Lo que se guarda es `ContenidoProyecto`, en `contratos/proyecto.py`, y se lee en `leerContenido`, de
  `estado/archivo.ts`. Un campo nuevo tiene que tener un valor de partida, para que se abran los proyectos
  anteriores. Además hay que subir `VERSION`, en `proyecto/formato.py`, y seguir leyendo la 1: la aplicación
  anterior no conoce el campo, y así dice que el proyecto es más nuevo.
- La imagen de fondo de la fase 9 va en el ZIP y en la copia automática, junto a la canción.
- Lo que quite lo que hay abierto tiene que pasar por `conPermiso`.

### 7D. Notas sin tubo

Bajo el piano roll, si hay notas sin tubo, dice cuántas y en qué tono caben más, con un botón para pasar a él.
También se pueden elegir de una vez y cambiarlas de octava, o añadir los tubos que faltan. En «Tubos» se ponen y
se quitan: por grupos (sostenidos, octava grave y aguda) o uno a uno, de Do3 a Do6.

**Comprobada, en Linux:**

- Una melodía en Re mayor, con 3 notas sin tubo, se arregla con un botón: −2 semitonos. En cada golpe, la nota
  que suena en la canción transportada es la del tubo, con menos de una décima de semitono de diferencia.
- Con 13 tubos los nombres se leen, y el dibujo a 1080p tarda una mediana de 3,3 ms con el fondo oscuro y 4,3 ms
  con el blanco (el límite es 8), con la tarjeta gráfica simulada. Se mide en `/medida/?tubos=13`.
- Los tubos se guardan en el proyecto, y uno de la versión 1 se abre con los ocho de partida.

La prueba de 7C que comparaba el dibujo miraba la forma de onda, no la vista previa. Ahora compara la vista previa
con bloques cayendo, y es idéntica.

Lo que se decidió:

- **El mejor tono** es en el que caben más notas. Si hay varios, el que menos cambia la canción, y a igualdad, el
  de subir. No tiene en cuenta cuánto duran las notas.
- Se transporta con la calidad que haya elegida en el panel del tono.
- Los sostenidos se escriben con «#»: la letra del vídeo no tiene el signo «♯». La octava grave lleva un 3 («Do3»)
  y las agudas, comillas («Do'», «Do''»). Cada nota tiene el mismo color en todas las octavas.
- **Los colores de los sostenidos son provisionales**, como los demás: no están confirmados con el fabricante.
- Los tubos son del aula, como sus nombres y colores: una canción nueva sale con los que haya.
- Con más de unos 25 tubos los nombres salen pequeños. No se impide.

Para las fases siguientes:

- Los tubos que hay están en `usarProyecto().tubos`. La escena los tiene cuando Python la ha vuelto a componer.
- El formato de los proyectos va por la versión 2. Sigue leyendo la 1.

### 8A. Grabar tocando

Con el piano roll activo, las teclas del ordenador son un piano: de la A a la Ñ las blancas y encima las negras,
con Z y X para cambiar de octava. **Grabar tocando** cuenta un compás y escribe lo que se toca, sobre toda la
canción o sobre el trozo que se repite. Al terminar se ajusta a la rejilla, y un solo «Deshacer» quita la toma.

**Comprobada, en Linux:**

- Pulsaciones simuladas en instantes conocidos caen en su tick exacto: a velocidad normal, al 50 % y repitiendo un
  trozo, hasta la vuelta 41.
- El retraso sin ajustar es de 13 ms como mucho (el límite es 30). Se mide grabando el sonido que sale del navegador: es
  la diferencia entre donde suena la tecla y donde queda escrita. **No incluye** lo que tardan el teclado, los
  altavoces ni la persona: eso lo mide «Medir el retraso».

La primera medida en Windows dio hasta 36 ms: el sonido de cada nota se calculaba la primera vez que se tocaba, y
eso cuesta unos 12 ms. Ahora se preparan al entrar en el piano roll y al cambiar de octava.

Con eso pasa también en Windows
([ejecución](https://github.com/guillesanper/tubos-al-compas/actions/runs/51815290441)): de −3,9 a 6,5 ms a velocidad
normal, de 0,1 a 7,5 al 50 % y de −1,8 a 11,4 repitiendo. La integración continua escribe estas cifras cada vez.

Lo que se decidió:

- Las teclas van por su sitio y no por su letra. Las letras que se ven son las del teclado español.
- Se empieza en el compás del cursor, o en el 1 si la canción está detenida. En la cuenta atrás la canción calla.
- Adelantarse a la primera nota vale hasta media casilla de la rejilla, y como poco 100 ms.
- Al repetir, lo que se toca en una vuelta se oye en la siguiente. Lo que se adelanta al final de una vuelta va al
  principio del trozo.
- La toma cuenta como cambio sin guardar y va en la copia automática desde la primera nota.
- El retraso al tocar se suma a la latencia y, como ella, es del equipo: no se guarda.

Para las fases siguientes:

- `Reproductor.instanteAl(evento.timeStamp, retraso)` dice qué sonaba al ocurrir un evento.
- Lo que se guarda lleva la toma a medias: sale de `leerNotasConToma`, no de `leerNotas`.

### 8B. Importar y exportar MIDI

Bajo el piano roll, **Exportar MIDI** guarda las notas en un `.mid` con el tempo y el compás de la canción, e
**Importar MIDI** las trae de otro programa. Se elige la pista y, antes de aceptar, se ve cuántas notas entran y qué
se queda fuera. Si ya hay notas, pregunta si se sustituyen o se añaden. Un solo «Deshacer» lo quita.

**Comprobada, en Linux:**

- Exportar e importar devuelve exactamente las mismas notas: 45 combinaciones de compás (2/4, 3/4, 4/4 y 6/8), tempo
  con decimales, anacrusa, notas que se pisan y canción transportada, y 200 melodías al azar. En la pantalla, en 3/4,
  6/8 y 4/4, con anacrusa y con la canción a +2, 0 y −5.
- 3000 archivos estropeados al azar se leen o dan un mensaje, sin tocar nada de lo abierto.
- El peor archivo que se admite, de 1 MB y 333 000 notas, se lee en 1,4 s, y se puede cancelar. Al importar 5000 notas la
  pantalla no se para más de 17 ms.

**En Windows** ([integración](https://github.com/guillesanper/tubos-al-compas/actions/runs/51815290441),
[paquete](https://github.com/guillesanper/tubos-al-compas/actions/runs/51815288706)) pasan las mismas pruebas, salvo que
los tiempos de arriba no se han medido allí. Con la aplicación empaquetada y los diálogos de Windows se exporta, se
rechaza un archivo dañado sin cambiar las notas y se vuelve a importar en el mismo sitio. mido y packaging van en el
paquete, con sus licencias.

El autor ha abierto el `.mid` en otro programa y la ha aprobado.

Lo que se decidió:

- **Se exporta como suena**, no en el tono original: es lo que se ve en el piano roll, y así el otro programa puede
  tocar encima de la canción que se oye. Al importar, las notas suenan a la altura del archivo, y se guardan en el tono
  original, como las demás. Si entre medias se cambia el tono, siguen sonando a la altura del archivo.
- **Anacrusa:** un `.mid` no tiene nada antes del tick 0. El archivo empieza los compases enteros que hagan falta antes,
  y una marca de texto, «Compás 1», dice dónde está el compás 1. Los demás programas dibujan así cada nota en su pulso.
  Al importar, si está la marca, se cuenta desde ella. Si no, el compás 1 es el principio del archivo.
- **Notas que se pisan a la misma altura:** en un canal no se sabe de quién es cada final. La segunda va a otro canal de
  la misma pista. Caben 15 a la vez.
- El tempo se guarda en microsegundos enteros por negra, porque MIDI no admite más: a 97,3 son 0,2 ms de diferencia en 4
  minutos. No afecta al volver a importar.
- **Al importar no se usan el tempo ni el compás del archivo.** Si tiene varios tempos u otro compás, se avisa.
- Se quedan fuera, y se dice cuántas son: la percusión (canal 10), las notas que empiezan fuera de la canción o que no
  están en un piano, y las repetidas en el mismo sitio. A una nota sin final se le da una negra. Con otra resolución,
  cada nota va al tick más cercano.
- Se admite 1 MB, 200 pistas y 5000 notas por pista.
- mido pierde el tiempo de los metadatos que no conoce, y las notas siguientes se adelantarían. También rechaza archivos
  por una armadura rara. `_ignorar_metadatos`, en `midi/lectura.py`, evita las dos cosas.

La prueba de repetir un trozo 50 veces fallaba a veces en Linux, con hasta 5,5 ms de error en un golpe suelto. Era de
la medida: Chromium da a veces el mismo instante a varios bloques seguidos, y la prueba los ponía unos encima de otros.
Ahora los pone en fila: en 36 tandas seguidas, todas con bloques así, el error es de 0,18 ms. El límite sigue en 1 ms.

Para las fases siguientes:

- `ui/Dialogo.tsx` es la ventana de las preguntas. La usan la de guardar y la de elegir pista.
- `Puente` recibe un `Origenes` para cada clase de archivo que se abre. La imagen de fondo tiene el suyo.

### 9. Imagen de fondo

En **Ajustes**, **Elegir imagen…** pone una foto PNG, JPG o WebP detrás de los tubos. Rellena el cuadro y se recorta lo que
sobra. **Oscurecer la imagen**, o **Aclarar la imagen** con el fondo blanco, la ajusta para que se lea todo. Va en el
vídeo, en el proyecto y en la copia automática.

**Comprobada, en Linux:**

- **Vista previa y vídeo.** Comparados punto por punto a 720p en tres instantes. La media de cada color cambia 1,2
  niveles de 255 como mucho: es la misma imagen. Cada punto cambia de media 1,5 con FFmpeg y 1,7 con WebCodecs, por lo
  que se pierde al comprimir. Con una imagen inventada que es casi todo grano, 2,4 y 4,7.
- **Contraste**, con el ajuste de partida y cinco imágenes: clara, oscura, con mucho detalle, blanca y negra. El título
  da 5,4 o más (lo recomendado es 4,5) y las líneas 3,1 o más (3). Con cualquier otra foto no puede ser peor: los
  extremos son el blanco y el negro.
- **Dibujo a 1080p**, con la tarjeta gráfica simulada: 4,4 ms de mediana con 8 tubos y con 13 (el límite es 8). Sin imagen,
  4,3 y 3,1. Al mover el control, cada paso cuesta 34 ms.
- **Sincronía**: la misma con imagen que sin ella, 16,3 ms como mucho (el límite es un fotograma, 16,7) y sin deriva.
- **Peso y tiempo** de 20 s a 1080p60:

  | | Sin imagen | Con una foto | Con mucho detalle |
  |---|---|---|---|
  | WebCodecs | 32 MB, 12,2 s | 33 MB, 12,0 s | 34 MB, 11,8 s |
  | FFmpeg | 12 MB, 32,2 s | 15 MB, 30,8 s | 35 MB, 34,5 s |

- Una foto de 48 millones de píxeles se prepara en 0,5 s si es JPG y en 2,1 si es PNG, y se puede cancelar.
- Al guardar, abrir y recuperar la copia vuelve la misma imagen, byte a byte, y la pantalla es idéntica.

**En Windows** ([integración](https://github.com/guillesanper/tubos-al-compas/actions/runs/51857488749),
[paquete](https://github.com/guillesanper/tubos-al-compas/actions/runs/51857486914)) pasan las mismas pruebas. La diferencia
entre la vista previa y el vídeo es la misma que en Linux, y la sincronía con FFmpeg a 1080p60 también. Con la aplicación
empaquetada y los diálogos de Windows se rechaza un archivo falso, se pone una foto de 12 millones de píxeles, se
exporta, se guarda, se abre sin la foto original, que se ve exactamente igual, y se recupera tras terminar a la fuerza.
Pillow va en el paquete, con su licencia. **No se han medido allí** el tiempo de dibujo ni, a 1080p, la sincronía con
WebCodecs: a 720p sí.

Lo que se decidió:

- **Qué se guarda:** la imagen ya preparada, y no el archivo original. Es un PNG de 1920 × 1080 como mucho, recortado por
  el centro. Así el proyecto pesa pocos megas más y no lleva los datos de la foto, como el sitio donde se hizo.
- **Orientación:** se gira como dice la foto. **Color:** se convierte a sRGB, que es el del vídeo.
- **Transparencias:** se conservan. Por ellas se ve el fondo elegido, oscuro o blanco.
- **Animadas:** se usa el primer fotograma, y se avisa.
- Una imagen pequeña no se amplía al prepararla, sino al dibujarla. Se ve borrosa, pero no se rechaza.
- **El ajuste** tapa la imagen con el color del fondo elegido. Empieza en el 65 %. Al cambiar de imagen se conserva.
- Con imagen, las líneas y el número de compás tienen más contraste que sin ella. Sin imagen, todo sigue igual.
- **Límites:** 100 MB y 60 millones de píxeles. Se miran antes de decodificarla.
- **Un proyecto sin su imagen**, o con ella dañada, se abre con todo lo demás y dice qué ha pasado.
- **Pillow** (licencia MIT-CMU) es una dependencia nueva. FFmpeg y el navegador también leen imágenes, pero dan por
  buena una cortada a la mitad, y no permiten comprobar igual el tamaño, los giros y el color de los tres formatos. Se
  deja fuera del paquete su parte de AVIF, que no se usa.

Para las fases siguientes:

- El formato de los proyectos va por la versión 3. Sigue leyendo la 1 y la 2.
- La interfaz nombra la imagen por su `id`, que es el SHA-256 de la preparada. Python solo guarda las que ha preparado.
- `AjustesVista.imagen` lleva la imagen decodificada y su velo. `piezas.ts` la dibuja una vez y no en cada fotograma.
- El vídeo usa el rango de color completo. Para comparar un fotograma está `leer_fotograma`, en `herramientas/exportacion.py`.

### 10. Cierre

Trabajo en: `herramientas`, `pruebas` y `docs`.

- Recorrido completo en Windows con la aplicación empaquetada: canción, notas, imagen, guardado y vídeo.
- [Guía de uso](GUIA.md) y prueba manual 4.17.

**Terminada si:** el autor crea de principio a fin el vídeo de una canción suya con el MSI instalado.

`herramientas/principio_a_fin.py` hace lo que haría el autor, solo con la interfaz: abre una canción en Re mayor que no
cabe en los tubos, ajusta el tempo con dos marcas, escribe la melodía, cambia al mejor tono, pone una foto y guarda.
Después borra la canción y la foto, cierra la aplicación, abre el proyecto, exporta a 1080p60 y mide el vídeo.

**En Linux**, con los diálogos simulados: están las 32 notas y el desfase máximo es de 14,7 ms (el límite es 16,7), con la
canción transportada.

**En Windows** sale la misma medida, con la [aplicación
empaquetada](https://github.com/guillesanper/tubos-al-compas/actions/runs/51929809996) y con la [instalada desde el
MSI](https://github.com/guillesanper/tubos-al-compas/actions/runs/51929811696) por un usuario sin permisos, con los diálogos
de Windows. Al desinstalar no queda ningún rastro.

Se corrigió un fallo: WebView2 dejaba su perfil y descargas a medias en la carpeta temporal de Windows si la aplicación
terminaba a la fuerza, y allí seguían después de desinstalar. Ahora van en la carpeta de la sesión, que se limpia sola.
No se había visto porque la prueba del instalador no se repetía desde la 5B.

Sin probar: una canción real y un Windows 11 de verdad. Es lo que falta para darla por terminada, con la prueba 4.17.

Para las fases siguientes:

- El piano roll enseña lo que hay alrededor del cursor. Después de marcar el final de la canción hay que volver al
  principio para escribir allí.
- Al cerrar una fase hay que lanzar «Pruebas a fondo» también con parte=instalador, no solo con parte=paquete.
- En Actions, las pruebas de la pantalla van en un paso aparte en Windows: todas juntas tardaban 13 minutos y medio de 15.

### 11. Detectar el tempo al abrir la canción

La pidió el autor después de la fase 10. En el [plan](PLAN_FASE_1.md) estaba fuera.

Trabajo en: `audio/ataques.py`, `audio/deteccion.py`, `contratos/escena.py`, `ui/PanelRitmo.tsx` y `estado/ritmo.ts`.

- Al abrir una canción aparecen puestos el tempo y el compás 1. Se busca dentro del mismo trabajo que la importa, con su
  progreso y su botón de cancelar.
- Botones para corregir lo que más falla: mitad, doble, compás 1 un pulso antes o después, y volver a lo detectado.
- Si el tempo cambia o no hay un pulso claro, se dice y no se propone ninguno.
- Marcar el ritmo a mano sigue igual.

- **Nuevo proyecto…** abre un formulario con el nombre, la canción y el compás. Lo pidió el autor al probarla: antes el
  proyecto empezaba al elegir la canción, y «Nuevo», que salía apagado, parecía decir que no se podía crear ninguno. Si la
  canción falla, el formulario se queda abierto con lo escrito. El botón de vaciar ha desaparecido.

**Terminada si:** con una canción de tempo fijo, el metrónomo coincide de principio a fin sin marcar nada, como mucho tras
pulsar esos botones, y con una de tempo variable no se da un número falso.

Cómo lo hace, sin dependencias nuevas ni conexión:

1. `ataques` mide 200 veces por segundo cuánto sube el volumen en 24 bandas, de graves a agudas.
2. El pulso aproximado sale de comparar la canción consigo misma, y el exacto, de la canción entera.
3. La canción se mira por trozos. Si el pulso no está en su sitio en todos, el tempo no es fijo.
4. El golpe más fuerte puede ser un contratiempo, como el platillo en la música de baile. En la duda decide la armonía,
   porque los acordes cambian en el pulso. Con lo mismo se elige el primer pulso del compás.

**Medido en Linux** con canciones inventadas de siete estilos y nueve tempos, de 62 a 172
(`herramientas/medir_deteccion.py`):

| Canciones | Resultado |
|---|---|
| 189 de tempo fijo, 40 s | Tempo exacto en 138 (73 %), doble o mitad en 47 (25 %) y equivocado en 4 (2 %) |
| De las 138, el pulso que más se separa | 10 ms |
| De las 138, compás 1 en su sitio | Todas, si se dice el compás al crear el proyecto. Con 4/4, falla en 9 de los 24 valses |
| 63 que aceleran un 6 % y 63 que respiran un 3 %, 45 s | Avisa en 124 de 126 |
| Una de 10 minutos | 6,7 s y 140 MB. El último pulso, a 1 ms |

**En Windows** pasan las mismas pruebas del detector. Con la [aplicación
empaquetada](https://github.com/guillesanper/tubos-al-compas/actions/runs/51972088500) y con la [instalada desde el
MSI](https://github.com/guillesanper/tubos-al-compas/actions/runs/51972090877), una canción a 96 se detecta sola y con ese
ritmo se hace el vídeo: 14,7 ms de desfase máximo (el límite es 16,7). Con una que pasa de 97 a 113 a la mitad, avisa. No se
han medido allí el tiempo ni la memoria.

El doble sale con canciones lentas, y la mitad, con las rápidas: es ambiguo también para quien escucha. Las 4 equivocadas son
de música electrónica a más de 150.

**Límites:**

- **El acierto con música de verdad no está medido.** Solo se han probado dos canciones con licencia libre, sin saber su
  tempo: han salido 93,000 y 94,001, números redondos como los que se ponen al componer con ordenador. Falta la prueba 4.18.
- El compás no se detecta: lo dice el usuario al crear el proyecto. Si lo cambia después, puede tener que mover el compás 1.
- Lo que cambia de tempo muy poco puede pasar por fijo. Por eso el mensaje pide escuchar también el final.

Para las fases siguientes:

- `elegir_cancion()` abre el diálogo y da un identificador, y `importar_cancion(cancion, compas)` la prepara. La interfaz
  sigue sin poder pedir una ruta. El formulario está en `estado/nuevo.ts` y `ui/NuevoProyecto.tsx`.
- `Proyecto.deteccion` dice cómo ha ido. Es nulo en la demostración y al abrir un proyecto, que ya lleva su ritmo.
- `herramientas/canciones_con_ritmo.py` inventa canciones de tempo conocido, con músicos que se equivocan unos milisegundos.
- En las pruebas de la pantalla, `transportar` espera a que no haya ninguna barra de progreso. No vale si hay otra tarea en
  marcha: hay que esperar el texto del resultado. Por eso una prueba del guardado fallaba a veces en Windows.
