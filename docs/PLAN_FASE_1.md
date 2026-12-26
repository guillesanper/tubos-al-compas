# Tubos al compás: plan de la fase 1

**Estado:** aprobado. Lo que se ha construido está en [FASES.md](FASES.md).

## 1. Qué se podrá hacer

El profesor carga una canción, saca sus notas escuchándola, elige una imagen de fondo y exporta el vídeo:

1. Abre su canción e indica el tempo, el compás y dónde empieza el compás 1.
2. Escribe las notas en un piano roll, con el ratón o tocando con las teclas del ordenador mientras suena.
3. Ve los tubos en la vista previa y exporta el vídeo, con su imagen de fondo.
4. Guarda el proyecto y sigue otro día.

Siguen valiendo el contexto, las decisiones cerradas, el modelo de tiempo y las reglas de trabajo del
[plan de la fase 0](PLAN_FASE_0.md), secciones 1, 2, 5 y 7.

### Decidido por el autor

- Se toca con el ratón y con las teclas del ordenador. No hay teclado MIDI.
- Las notas sin tubo se pueden escribir. Se marcan y se ofrece transportar o añadir tubos.
- Cada canción tiene un tempo fijo.
- Primero la canción propia y el piano roll. La imagen de fondo, V2, va después.
- El vídeo lleva solo el sonido de la canción, sin el de los tubos.
- El aula tiene ocho tubos, de Do a Do, sin sostenidos ni más octavas.

### Fuera de esta fase

Sacar las notas automáticamente del audio, detectar los acordes, varios tempos en una canción,
teclados MIDI, generar acompañamientos y el modo aula. El modo aula espera al resto del documento de
requisitos, que está incompleto desde su sección 12.

## 2. Orden

Cada fase deja `master` funcionando y termina con la aprobación del autor.

| Fase | Contenido | Al terminar |
|---|---|---|
| 6A | Tu canción en la vista previa y en el vídeo | Sale un vídeo de tu canción, todavía sin notas |
| 6B | Tempo, compás y compás 1 | Las líneas de pulso van con la música |
| 7A | Piano roll: poner, mover y borrar notas | **Primer vídeo completo con tu canción** |
| 7B | Piano que suena, repetir un trozo y oír más lento | Se sacan las notas de oído con comodidad |
| 7C | Guardar y abrir proyectos | El trabajo no se pierde |
| 7D | Notas sin tubo | La melodía cabe en los tubos |
| 8A | Grabar tocando con las teclas | Se escribe a la vez que se escucha |
| 8B | Importar y exportar MIDI | Se intercambia con otros programas |
| 9 | V2, imagen de fondo | Está en el plan de la fase 0, sección 9 |
| 10 | Pruebas en Windows, guía y MSI | La fase 1, lista para usar |

La fase 9 no depende de las del piano roll: se puede adelantar a cualquier punto después de la 6A.

## 3. Decisiones de diseño

### La cuadrícula y el audio

El segundo 0 es el principio del audio, pero la música casi nunca empieza justo ahí. El autor marca dónde
cae el compás 1, y la cuadrícula se alarga hacia atrás en compases enteros hasta cubrir el principio:

```
tick 0       principio del último compás que empieza en el segundo 0 o antes
desplazo     segundo en el que cae el tick 0: entre menos un compás y 0
t(tick)      desplazo + tick * 60 / (negras_por_minuto * 480)
```

Así todos los ticks son positivos y se pueden escribir las notas de una anacrusa. Los compases anteriores
al 1 se ven en el piano roll, sin número. En el vídeo las líneas empiezan en el compás 1.

`construir_escena` pasa a recibir `desplazo` y la duración del audio, que es la del vídeo. Los golpes, los
pulsos y los compases que queden fuera del audio no entran en la escena. La demostración usa
`desplazo = 0` y no debe cambiar.

### El tempo tiene que ser exacto

*Añadido en la fase 11, a petición del autor: la aplicación propone el tempo y el compás 1 al abrir la canción. Lo que sigue
es cómo se marca a mano cuando la propuesta no vale.*

Con 0,1 negras por minuto de error a 120, al cabo de 4 minutos el desfase es de 0,2 segundos. Marcar el
ritmo a mano no llega a esa precisión, así que se hace en dos pasos:

1. **Aproximado:** se pulsa una tecla al ritmo de la música, o se escribe el número.
2. **Exacto:** se marca el compás 1 y el principio de otro compás cerca del final. Entre los dos hay un
   número entero de pulsos, y el tempo sale de dividir.

Un metrónomo que suena encima de la canción permite comprobarlo en cualquier punto. Si la grabación no
tiene un tempo fijo no encajará, y la pantalla lo explica.

### Las notas

- Cada nota tiene posición, duración y altura. En el vídeo todos los bloques son iguales: la duración sirve
  para el piano roll y para el archivo MIDI.
- Se guardan en el **tono original** de la canción. El transporte es un solo ajuste que mueve a la vez el
  audio y las notas, para que nunca suene una cosa y se vea otra.
- Al escribirlas se ajustan a la cuadrícula: negra, corchea, semicorchea y tresillo de corchea, o libre.
- La escena la sigue construyendo Python, con cada cambio. La interfaz necesita además pasar de ticks a
  segundos para el cursor y la grabación: una tabla de casos común prueba que las dos cuentas coinciden.

### Una sola canción abierta

Hoy la demostración y «Tu canción» son paneles separados, con estados y reproductores distintos. Se unen
en un proyecto, que tiene la canción, el tempo, las notas, los tubos y los ajustes. La pantalla se reparte en tres
partes: **Canción**, **Notas** y **Vídeo**. La demostración pasa a ser un proyecto de ejemplo.

### El piano roll

- Se dibuja en Canvas 2D fuera de React, como la vista previa. Es un módulo aparte del motor del vídeo.
- Piano a la izquierda, tiempo hacia la derecha. Las filas con tubo llevan su color y las demás, gris.
- El piano y los sonidos se sintetizan con código propio: no hay grabaciones de terceros que licenciar.

| Teclas | Notas |
|---|---|
| Z S X D C V G B H N J M | de Do a Si, la octava de los tubos |
| Q 2 W 3 E R 5 T 6 Y 7 U | la octava siguiente |
| RePág y AvPág | subir y bajar una octava |
| Espacio | reproducir y pausar |

Se usa la posición física de la tecla, así que sirve con cualquier idioma de teclado. Mientras se escribe en
un campo de texto, las teclas no tocan notas.

### Oír más lento

A 75 % y 50 %, sin cambiar el tono. Rubber Band crea la versión lenta la primera vez que se pide, y
después está guardada, como los transportes. El reproductor sigue usando el reloj del `AudioContext`. La
alternativa, cambiar la velocidad en el navegador, bajaría el tono y confundiría al sacar las notas.

### El archivo del proyecto

`.tubos` es un ZIP con un JSON con número de versión, una copia de la canción original y la imagen de
fondo. Se puede mover a otro equipo sin que falte nada. Se escribe con otro nombre hasta terminar, como los
vídeos, y nunca se modifica el archivo original de la canción.

Hay además una copia de seguridad automática en `%LOCALAPPDATA%\TubosAlCompas`. Es trabajo del usuario:
al desinstalar no se borra.

## 4. Fases

### 6A. Tu canción en la vista previa y en el vídeo

Trabajo en: `musica/escena.py`, `contratos`, `api`, `frontend/src/estado` y `ui`.

- Primero, arreglar dos pruebas de pantalla que fallan a veces por comprobar antes de tiempo:
  `test_cerrar_los_dialogos_sin_elegir_no_cambia_nada` y
  `test_al_abrir_el_resultado_no_se_ofrece_cancelar`. Cuando fallan, Actions no crea el MSI.
- Contrato del proyecto, y una sola canción abierta para la demostración y la propia.
- `desplazo` y duración del audio en la escena.
- La versión transportada es la que suena en la vista previa y en el vídeo.
- Título editable, con el nombre del archivo como punto de partida.

**Terminada si:** una canción en MP3, WAV, FLAC y OGG se ve en la vista previa y se exporta por las dos
vías, con y sin transporte; el vídeo dura lo que el audio más la anticipación, con un fotograma de margen; la
escena de la demostración es idéntica a la de antes; y las dos pruebas pasan 50 veces seguidas.

### 6B. Tempo, compás y compás 1

Trabajo en: `musica`, `frontend/src/audio`, `estado` y `ui`.

- Forma de onda de la canción, para marcar puntos con el ratón. La calcula el backend, reducida.
- Tempo a pulso y tempo exacto con dos marcas. Compases de 2/4, 3/4, 4/4 y 6/8.
- Metrónomo sobre la canción.

**Terminada si:** con una canción sintetizada de 4 minutos a 97,3 negras por minuto y marcas con hasta 20 ms de
error, el último pulso queda a menos de 30 ms de su sitio; el metrónomo coincide con la cuadrícula en menos de
5 ms; y el autor lo consigue con una canción suya.

### 7A. Piano roll

Trabajo en: un módulo nuevo, `frontend/src/piano-roll`, y `estado`.

- Poner, elegir, mover, alargar, copiar, pegar y borrar notas. Deshacer y rehacer.
- Acercar y alejar, desplazarse, y un cursor que sigue a la música.
- La vista previa cambia con cada nota.
- Todo se puede hacer también con el teclado.
- Las notas sin tubo se ven marcadas y no entran en la vista previa. Al exportar se avisa de cuántas son.

**Terminada si:** un vídeo con las notas escritas a mano en una canción cumple el límite de sincronía de la
fase 0, un fotograma y sin deriva; con 1000 notas, dibujar el piano roll no pasa de 8 ms de mediana; deshacer
hasta el principio y rehacer deja las mismas notas; y cabe en la ventana de 960×640.

### 7B. Piano y escucha

Trabajo en: `frontend/src/audio`, `piano-roll` y `audio/transporte.py`.

- El piano suena al pulsarlo, y una nota suena al ponerla o moverla.
- Oír las notas escritas a la vez que la canción, con un volumen para cada una. *Elegir entre la canción,
  las notas o las dos se adelantó a la 7A, a petición del autor. Faltan los volúmenes.*
- Repetir un trozo elegido, y velocidad al 100, 75 y 50 %.

**Terminada si:** las notas suenan a menos de 5 ms de su sitio en la canción, medido en la salida grabada; repetir 50
veces un trozo no acumula desfase; las versiones lentas conservan el tono con menos de 5 cents de error; y
al autor le resulta cómodo sacar una melodía.

### 7C. Guardar y abrir proyectos

Trabajo en: un módulo nuevo, `backend/tubos/proyecto`, `api` y `estado`.

- Nuevo, abrir, guardar y guardar como. Aviso al cerrar o abrir otro con cambios sin guardar.
- Copia automática, y oferta de recuperarla si la aplicación se cerró mal.
- Errores claros con un archivo dañado, de una versión más nueva o que no es un proyecto. Al abrir, el ZIP se
  trata como no fiable: se limitan los tamaños y no se escribe fuera de su carpeta.

**Terminada si:** al abrir lo guardado, la escena es idéntica; si falla el guardado, el archivo anterior
sigue entero; tras terminar la aplicación a la fuerza se recupera lo hecho hasta 30 segundos antes; y al
desinstalar se conserva la copia.

### 7D. Notas sin tubo

Trabajo en: `musica`, `instrumentos`, `piano-roll` y `ui`.

- **Buscar el mejor tono:** prueba los transportes de -12 a +12 semitonos, dice cuántas notas caben en
  cada uno y propone el que menos cambia la canción. Mueve el audio y las notas.
- **Cambiar de octava** las notas elegidas, sin tocar el audio.
- **Añadir tubos:** los sostenidos y la octava grave o aguda, con nombre y color configurables. También
  quitar los que no se usan, para que los demás salgan más anchos.

**Terminada si:** una melodía en Re mayor se arregla con un solo botón; las notas y el audio transportados
coinciden en altura; y con 13 tubos los nombres se leen y el dibujo no pasa de 8 ms.

### 8A. Grabar tocando

Trabajo en: `piano-roll`, `audio` y `estado`.

- Cuenta atrás de un compás, y grabar sobre todo o sobre el trozo que se repite.
- Las notas se ajustan a la cuadrícula al terminar. Un solo «deshacer» quita la toma.
- Un ajuste para el retraso del teclado, con una prueba para medirlo.

**Terminada si:** pulsaciones simuladas en instantes conocidos caen en su tick, también a velocidad lenta y en
la vuelta de una repetición; el retraso sin ajustar no pasa de 30 ms; y el autor graba una melodía.

### 8B. MIDI

Trabajo en: un módulo nuevo, `backend/tubos/midi`, `api` y `ui`.

- Exportar las notas a un `.mid` con el tempo y el compás.
- Importar un `.mid`, eligiendo la pista. Sus notas se colocan desde el compás 1, con el tempo de la canción.
- Dependencia nueva prevista: `mido`, licencia MIT, para leer y escribir MIDI. Se confirma la licencia y se
  anota al añadirla.

**Terminada si:** exportar e importar devuelve las mismas notas, un archivo dañado se explica con un
mensaje, y el autor abre el `.mid` en otro programa.

### 9. Imagen de fondo

Es V2, en la sección 9 del plan de la fase 0. La imagen se guarda en el proyecto, así que cada canción
recuerda la suya. No se incluyen fondos de serie. El final del encargo de V2 había llegado cortado: el
autor ha confirmado que no falta nada.

### 10. Cierre

- Recorrido completo en Windows con la aplicación empaquetada: canción, notas, imagen, guardado y vídeo.
- Pruebas manuales nuevas y guía breve de uso.

**Terminada si:** el autor crea de principio a fin el vídeo de una canción suya con el MSI instalado.

## 5. Riesgos

| Riesgo | Qué se hace |
|---|---|
| Canciones sin tempo fijo, aunque lo parezcan | Se detecta de oído con el metrónomo en 6B. Admitir cambios de tempo queda para después: el modelo ya los permite |
| Retraso del teclado y de los altavoces, sobre todo con Bluetooth | Ajuste en 8A. Se recomienda usar cable |
| Memoria: cada minuto de audio abierto ocupa unos 23 MB, y hay varias versiones | Solo están abiertas la que suena y la que se compara. Se mide en 7B con una canción de 10 minutos |
| Unir los dos paneles puede estropear el transporte | Las pruebas de pantalla actuales tienen que seguir pasando en 6A |
