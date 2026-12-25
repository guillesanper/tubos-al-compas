# Tubos al compás: plan de la fase 0

La arquitectura está aprobada. Esta fase demuestra que la base técnica funciona
antes de construir el producto.

## 1. Contexto

Aplicación de escritorio para Windows 11 con la que un profesor de Música de Primaria
crea vídeos *play along* para Boomwhackers: carga una canción, la transporta,
genera o edita un acompañamiento y exporta un vídeo sincronizado.

- Interfaz, documentación y mensajes de commit en español.
- Funciona sin conexión, sin cuentas y sin tarjeta gráfica dedicada.
- Uso propio del autor. Licencia GPL-3.0.
- Diseño visual original. No copiar el de ningún canal ni usar logotipos ajenos.

## 2. Decisiones cerradas

No cambiarlas sin preguntar.

| Tema | Decisión |
|---|---|
| Backend | Python 3.12, pywebview, Pydantic, NumPy |
| Frontend | React, TypeScript, Vite, Zustand. Canvas 2D fuera del ciclo de React |
| Dibujo | Un único motor en TypeScript para vista previa, aula y vídeo |
| Exportación | WebCodecs en un Worker. Plan B: fotogramas a FFmpeg con x264 |
| Contenedor MP4 | Mediabunny en el Worker. FFmpeg une vídeo y audio |
| Transporte | Rubber Band por línea de comandos, siempre desde el audio original |
| Multimedia | Servidor en 127.0.0.1. Nunca Base64 por el puente |
| Empaquetado | PyInstaller en modo onedir y MSI por usuario con WiX 5.0.2 |

WiX 5.0.2 se fija porque la cuota de mantenimiento empezó en la versión 6.
Si no sirve, preguntar antes de aceptar las condiciones de una versión posterior.

Versiones consultadas el 24-12-2026, como punto de partida: pywebview 6.2.1,
PyInstaller 6.22.3, React 19.3.1, Vite 8.4.6, TypeScript 7.1.2, Zustand 5.1.1,
Mediabunny 1.66.8, Vitest 5.1.2, Lexend (Fontsource) 5.3.1.
Fijar versiones exactas y guardar los archivos de bloqueo.

## 3. Dónde se prueba cada cosa

El entorno remoto de desarrollo es Linux. No puede ejecutar WebView2 ni instalar un MSI.

- **En remoto:** pruebas unitarias, motor de dibujo, servidor, transporte y
  exportación con Chrome o Chromium sin interfaz.
- **En GitHub Actions (`windows-latest`):** pruebas, compilación con PyInstaller,
  creación del MSI, instalación y desinstalación silenciosas, y arranque básico.
- **A mano, en el equipo del autor:** ventana real en WebView2, exportación
  completa, escucha del transporte y sensación de sincronía.

Nunca dar por probado en Windows algo que solo se ha probado en Linux.
En Linux, instalar `ffmpeg` y `rubberband-cli` con apt. Su versión de Rubber Band
puede ser anterior a la de Windows: anotarlo al comparar resultados.

## 4. Estructura

```
backend/tubos/     api, servidor, trabajos, audio, exportacion,
                   musica, instrumentos, contratos, rutas
frontend/src/      ui, estado, puente, audio, motor-animacion, exportador
herramientas/      verificador de sincronía, generador de la demostración
instalador/        tubos.spec, Package.wxs, compilar.ps1
pruebas/           pruebas de Python
docs/              este plan, decisiones, pruebas manuales
.github/workflows/ integración continua
preparar.ps1       preparación del equipo de desarrollo
```

Los modelos Pydantic son la fuente de los contratos. Los tipos de TypeScript
se generan a partir de ellos y una prueba avisa si no coinciden.

## 5. Modelo de tiempo

- Posiciones musicales en ticks enteros, 480 por negra.
- Un mapa de tempo convierte ticks en segundos y admite cambios de tempo.
- En 6/8, 9/8 y 12/8, el pulso es la negra con puntillo.
- Altura de los tubos: la nota MIDI es la referencia. Do4 = 60.

Para un golpe en `t_i`, con anticipación `A` y recorrido `D`:

```
aparición      t_i - A
velocidad      v = D / A
borde inferior y(t) = y_tubo - v * (t_i - t)
desaparición   t_i + duración del destello
```

`dibujar(contexto, escena, t)` es una función pura: mismo `t`, misma imagen.
Prohibido acumular tiempos por fotograma o usar `setTimeout` como reloj.
En la vista previa, `t` sale de `AudioContext` y se corrige con la latencia.
En la exportación, `t = n / fps`.

La anticipación es el único control. La velocidad de caída se deriva de ella.

## 6. Bloques de trabajo

Todos en la rama `master`, en este orden. El reparto en fases pequeñas y su
estado están en [FASES.md](FASES.md).

### Bloque 1. Esqueleto

- Estructura, `LICENSE`, `.gitignore`, `README.md` y `docs/DESARROLLO.md` breve
  con los comandos, las decisiones cerradas y las reglas de la sección 7.
- Ventana de pywebview que carga el frontend compilado.
- Servidor local con puerto aleatorio, clave por sesión, comprobación de la
  cabecera `Host`, lectura por rangos y acceso limitado a archivos registrados.
- Tareas con `job_id`, progreso, cancelación, errores y limpieza de temporales.
  Cancelar debe terminar también los procesos externos.
- `preparar.ps1`: crea el entorno, instala dependencias y descarga FFmpeg y
  Rubber Band comprobando su SHA-256.
- Integración continua en Linux y Windows.

**Superado si:** las pruebas pasan en ambos sistemas, una petición sin clave o a
un archivo no registrado se rechaza, y un solo comando abre la aplicación.

### Bloque 2. Animación y audio

- Ocho tubos diatónicos, de Do4 a Do5, con colores y nombres configurables.
- Tubos con la parte superior alineada en la línea de golpe y longitudes
  proporcionales a las reales.
- Bloques que caen, destello e impacto breve, líneas de pulso y de compás,
  barra de progreso y título.
- Reproducir, pausar, detener, buscar y ajustar la latencia.
- Demostración: *Himno de la alegría* sintetizado por el programa, con audio en
  Re mayor y golpes para los tubos de Do mayor. Sirve también para el bloque 4.

Colores de partida: Do rojo, Re naranja, Mi amarillo, Fa verde claro, Sol verde
oscuro, La violeta, Si rosa. No están confirmados con el fabricante, así que son
configurables. No depender solo del color: Fa y Sol pueden confundirse.

**Superado si:** hay pruebas de las fórmulas, buscar un instante da la misma
imagen que llegar reproduciendo, y dibujar un fotograma a 1080p tarda menos de
8 ms de mediana en el entorno de pruebas. Si no se alcanza, medir e informar.

### Bloque 3. Exportación

- Worker con `OffscreenCanvas`, control de la cola del codificador y
  cancelación. 720p y 1080p, a 30 y 60 fps.
- Detección de la compatibilidad con H.264 y paso automático al plan B.
- Audio AAC. El MP4 final se crea con otro nombre y se renombra al terminar.
- `herramientas/verificar_sincronia.py`: mide en el MP4 el destello del tubo y
  el golpe de audio, y calcula desfase inicial, final, máximo y deriva.

**Superado si:** un vídeo de 5 minutos a 1080p60 tiene un desfase máximo de un
fotograma (16,7 ms) y sin deriva apreciable, por ambas vías. Informar del tiempo
de exportación y del pico de memoria.

### Bloque 4. Transporte

- Importar MP3, WAV, FLAC y OGG, y decodificar una sola vez a WAV canónico.
  Análisis, reproducción y exportación usan ese archivo.
- Tres variantes: motor R2, motor R3 y R3 conservando formantes.
- Comparar original y resultado, restaurar y exportar el audio.
- Caché por contenido, semitonos y variante.

**Superado si:** el original no cambia (mismo SHA-256), la duración difiere menos
de 10 ms, se conservan los dos canales, y un tono de prueba cambia los semitonos
pedidos con un error menor de 5 cents. La calidad la aprueba el autor de oído.

### Bloque 5. Instalador

- PyInstaller en modo onedir con frontend, FFmpeg, Rubber Band y sus licencias.
- MSI por usuario, sin permisos de administrador, con acceso directo,
  actualización y desinstalación limpias.
- Si falta WebView2, mostrar un mensaje claro con la solución.
- MSI disponible como artefacto de GitHub Actions.
- `docs/PRUEBAS_MANUALES.md` con pasos y resultados esperados para el autor.

**Superado si:** Actions instala, arranca y desinstala el MSI sin restos en la
carpeta del programa, y el autor lo confirma en un Windows sin Python ni Node.

## 7. Reglas de trabajo

- Una fase cada vez. Al terminar, detenerse hasta que el autor la apruebe.
- Todos los commits van a `master`, con el usuario del autor.
- No publicar versiones.
- No subir canciones comerciales, binarios externos, vídeos ni instaladores.
- No añadir dependencias sin explicar para qué sirven y su licencia.
- Código por módulos. Sin archivos que concentren toda la lógica.
- Errores con mensajes en español que digan qué ha pasado y cómo resolverlo.
- Si un criterio no se cumple, decirlo con las medidas. No rebajar el criterio
  ni ocultar pruebas que fallan.

El informe de cada fase debe incluir: qué cambia, pruebas ejecutadas y sus
resultados, qué queda sin probar en Windows y qué debe comprobar el autor.

## 8. Fuera de esta fase

Análisis musical, detección de acordes, editor, grabación de golpes, generador,
modo aula, proyectos `.tubos` y modelos de inteligencia artificial.

El documento de requisitos original está incompleto a partir de la sección 12,
"Modo aula". El autor ha pedido planear la fase 1 sin él: está en el
[plan de la fase 1](PLAN_FASE_1.md).

## 9. Mejoras visuales

Pedidas por el autor al cerrar la fase 0. V1 está construida y aprobada. V2 va después del piano roll: es la fase 9 del
[plan de la fase 1](PLAN_FASE_1.md).

### V1. Tubos más bonitos

Como inspiración, los vídeos *play along* con tubos que indicó el autor («Boomwhackers, Emil, play
along»), por lo cuidados que se ven los tubos. Según la sección 1, el diseño tiene que ser propio: no se
copian sus dibujos, personajes, fondos ni logotipos.

Antes de empezar, el autor aporta el enlace y dos o tres capturas, y dice qué le gusta de cada una.

- Tubos que parezcan de plástico: volumen con degradados, un brillo a lo largo, boca abierta arriba y
  sombra suave, en vez del relleno plano con borde de ahora.
- Bloques que caen a juego con su tubo, y un golpe más vistoso: el tubo se mueve un poco y salta un
  destello.
- Sol se sigue distinguiendo de Fa sin depender del color, y los nombres se leen a distancia.
- Los colores siguen siendo configurables: brillos y sombras se calculan a partir del color del tubo.
- Se presentan dos o tres propuestas en imagen para que el autor elija antes de construir la definitiva.

Se cambia en `frontend/src/motor-animacion`, así que la vista previa y el vídeo mejoran a la vez.

**Superado si:** el autor aprueba el aspecto en la aplicación y en un vídeo proyectado, `dibujar` sigue
siendo una función pura, la mediana a 1080p no pasa de 8 ms y no empeora la sincronía.

**Construido:** de tres propuestas, el autor eligió la C, con fondo oscuro o blanco a elegir.

- Tubos cortados por abajo y a todo el ancho, con 10 píxeles entre ellos. Ya no enseñan su longitud.
- El bloque es una cápsula con el nombre de su nota. Su borde inferior llega al centro de la boca en
  el instante del golpe, con las fórmulas de la sección 5. Después el tubo se lo traga.
- Los bloques de Sol llevan dos anillos blancos, u oscuros si su color es muy claro. El tubo ya no los
  lleva: los quitó el autor.
- El golpe enciende el tubo, lo hunde hasta 13 píxeles y suelta un resplandor y chispas.

| Medida, en Linux y sin GPU | Resultado |
|---|---|
| Mediana a 1080p, fondo oscuro y blanco | 5,8 y 5,6 ms (percentil 95: 9,6 ms) |
| Vídeo de 5 minutos, WebCodecs en oscuro | desfase máximo de 16,3 ms, deriva de -0,1 ms |
| Vídeo de 5 minutos, FFmpeg en blanco | desfase máximo de 16,3 ms, deriva de -0,1 ms |

El vídeo pesa más, porque la imagen tiene más detalle: la demostración a 1080p60 con WebCodecs pasa de
12 a 57 MB. Falta medirlo en Windows.

### V2. Imagen de fondo del vídeo

- Elegir una imagen PNG, JPG o WebP con el diálogo de Windows, verla en la vista previa y quitarla.
- Encaje: rellenar recortando, sin deformarla. Un control la aclara u oscurece, para que se lean los
  tubos, las líneas y el título.
- La imagen llega por el servidor local, nunca en Base64 por el puente. Se respeta la orientación de las
  fotos y se reduce una sola vez, no en cada fotograma.
- El mismo fondo por las dos vías de exportación, WebCodecs y FFmpeg.
- Errores claros si el archivo no es una imagen, está dañado o es demasiado grande. El original no se
  modifica.

**Superado si:** el vídeo sale con el mismo fondo que la vista previa por las dos vías, los textos se leen
con fotos claras y oscuras, y la mediana a 1080p no pasa de 8 ms.

**Decidido:** se recuerda por canción, en su proyecto, y no hay fondos de serie. El final del encargo había llegado
cortado; el autor ha confirmado que no falta nada. Lo que se construyó está en [FASES.md](FASES.md), fase 9.
