# Pruebas manuales

Pasos para comprobar en un Windows 11 de verdad lo que no se puede comprobar solo. No hace
falta conocer el código. Todo junto lleva alrededor de dos horas. Si solo vas a hacer una, que sea la 4.17: es la que
cierra la fase 1. Cómo se usa la aplicación está en la [guía](GUIA.md).

Hace falta:

- Un equipo con Windows 11, mejor uno **sin Python ni Node.js**. También sirve Windows Sandbox.
- Altavoces o auriculares, mejor con cable: los de Bluetooth retrasan el sonido.
- Dos o tres canciones tuyas, alguna con voz y alguna que suene fuerte.

Marca cada prueba si pasa lo que dice «Resultado esperado». Si no, apunta el número, lo que ha
salido y, si hay un mensaje, su texto. El último apartado dice dónde está el registro de fallos.

## 1. Instalar

### 1.1. Descargar el instalador

1. Entra en GitHub con tu usuario y abre la
   [lista de ejecuciones](https://github.com/guillesanper/tubos-al-compas/actions/workflows/integracion.yml).
2. Abre la primera que tenga una marca verde y baja hasta «Artifacts».
3. Descarga `TubosAlCompas-msi` y descomprime el ZIP.

**Resultado esperado:** dentro hay un solo archivo, `TubosAlCompas.msi`. Los instaladores se borran
de GitHub a los 30 días.

### 1.2. Instalarlo

1. Haz doble clic en `TubosAlCompas.msi`.
2. Saldrá un aviso azul, «Windows protegió su PC». Es normal: es SmartScreen, que avisa de los
   programas sin firma digital, y este no la lleva porque cuesta dinero. Pulsa **Más información** y
   después **Ejecutar de todas formas**.

**Resultado esperado:** se ve una barra de progreso y la ventana se cierra sola, sin más mensajes.
**No pide la contraseña ni permiso de administrador.**

El navegador también puede avisar al descargarlo. Si Windows lo bloquea sin ofrecer la opción de
ejecutarlo, está activo el «Control inteligente de aplicaciones»: apúntalo y prueba en otro equipo.
No lo desactives solo para esto, porque puede que no se pueda volver a activar.

### 1.3. Abrirlo

1. Abre el menú Inicio, escribe «Tubos» y abre **Tubos al compás**.

**Resultado esperado:** en unos segundos se abre la ventana, con la versión arriba a la derecha y sin
ninguna ventana negra detrás. Están los botones del proyecto y dos apartados: «Canción» y «Programas de audio y vídeo». La ventana cabe entera en la pantalla y las letras se ven nítidas. Si
Windows está al 125 % o al 150 % (**Configuración**, **Pantalla**, **Escala**), apunta si se sale por
abajo.

### 1.4. Los programas que incluye

1. En «Programas de audio y vídeo», pulsa **Comprobar programas**.

**Resultado esperado:** salen `ffmpeg`, versión 9.1, y `rubberband`, versión 4.0.0.

## 2. Reproductor

### 2.1. Ver y oír la demostración

1. Pulsa **Abrir la demostración** y después **Reproducir**.

**Resultado esperado:** suena el *Himno de la alegría* y caen bloques de colores sobre ocho tubos.
Cada bloque entra en la boca de su tubo justo cuando suena su nota, y el tubo se hunde y destella. El movimiento es
fluido. La melodía que suena es la que se ve.

### 2.2. Pausar, buscar y detener

1. Pausa a mitad, arrastra la barra a otro sitio y pulsa **Reproducir**.
2. Arrastra la barra mientras suena.
3. Pulsa **Detener**.

**Resultado esperado:** al pausar se para la imagen y el sonido. Después de cada cambio, los dos
siguen desde el sitio nuevo y a la vez. Al detener, vuelve al principio.

### 2.3. Ajustes

1. Cambia la **Anticipación** a 4 segundos y reproduce.
2. Cambia la **Latencia** hasta que el destello y la nota coincidan lo mejor posible.
3. Cambia el nombre y el color de un tubo, y después restáuralos. Prueba amarillo, blanco y negro.
4. Cambia el **Fondo** a **Blanco** y exporta un vídeo.

**Resultado esperado:** con más anticipación los bloques caen más despacio, pero llegan a tiempo. Con
altavoces de cable, la latencia debería quedar cerca de 0 ms: apunta el valor. Los cambios de los
tubos y del fondo se ven al momento, los nombres se leen con cualquier color, y el vídeo sale con el fondo
elegido.

## 3. Exportar el vídeo

### 3.1. Un vídeo en 1080p

1. Con la demostración abierta, elige 1080p y 60 fotogramas, y pulsa **Exportar vídeo…**
2. Elige una carpeta. Mide cuánto tarda.

**Resultado esperado:** avanzan dos barras, «Imagen» y «Audio y archivo final», y al acabar se ve la
ruta y el tamaño. En la carpeta solo está el vídeo. Si aparece el aviso de que se usa FFmpeg,
apúntalo: significa que este equipo no puede usar la vía rápida.

### 3.2. Ver el vídeo

1. Abre el vídeo con la aplicación de Windows y, si puedes, súbelo como borrador a donde lo vayas a
   usar.

**Resultado esperado:** dura unos 40 segundos, se ve igual que en la aplicación y las notas coinciden
con los destellos al principio y al final.

### 3.3. Cancelar y sustituir

1. Exporta otra vez con el **mismo nombre**, acepta sustituirlo y pulsa **Cancelar** a mitad.
2. Abre el vídeo anterior.
3. Exporta otra vez con el mismo nombre mientras el vídeo está abierto en otro programa.

**Resultado esperado:** tras cancelar, el vídeo anterior sigue entero y no hay archivos de más. Si está
abierto, o lo sustituye o un mensaje dice que lo cierres. Nunca queda un vídeo a medias.

## 4. Tu canción

### 4.1. Importar

1. Pulsa **Nuevo proyecto…**, escribe un nombre y elige una canción en MP3. Mejor si su nombre o su carpeta
   llevan tildes, eñes o espacios. Pulsa **Crear proyecto**.
2. Repite con otros formatos que tengas: WAV, FLAC u OGG.

**Resultado esperado:** tarda pocos segundos, se ve su nombre y su duración, y al pulsar **Reproducir**
suena entera y bien. El archivo original no cambia.

### 4.2. Un archivo que no vale

1. Copia una foto, cambia el nombre de la copia para que termine en `.mp3` y crea un proyecto con ella.

**Resultado esperado:** un mensaje dice que no es una canción y qué hacer, y el formulario sigue abierto para elegir otra. La canción que hubiera antes
sigue abierta.

### 4.3. Transportar

1. Con una canción abierta, mueve **Tono** a +2 y pulsa **Transportar**. Mide cuánto tarda.
2. Vuelve a transportar a otro tono y pulsa **Cancelar** a mitad.
3. Vuelve a +2 y pulsa **Transportar** otra vez, si está activo.

**Resultado esperado:** la barra avanza y al acabar aparece «Escuchar», con «Transportada (+2
semitonos)» elegida. Cancelar es inmediato, sale «Transporte cancelado» y se conserva el resultado
anterior. Lo que ya se había
calculado sale casi al instante.

### 4.4. Comparar

1. Reproduce y cambia varias veces entre **Original** y **Transportada** mientras suena.

**Resultado esperado:** la canción sigue por el mismo sitio, sin saltos, huecos ni chasquidos: solo
cambia el tono. Una canción que suena muy fuerte puede quedar algo más baja al transportarla, pero no
debe sonar rota ni distorsionada.

### 4.5. Calidad

**Esta prueba decide si se aprueba el transporte.** Con dos canciones, una de ellas con voz:

1. Transporta a +2, −2 y +5 con cada **Calidad**: «Fina», «Fina, conservando el timbre» y «Rápida».
2. Escucha sobre todo las voces, los golpes de batería y los finales de las notas largas.

**Resultado esperado:** al menos una de las tres suena bien para usarla en clase con ±2 semitonos.
Apunta cuál prefieres para cada canción y qué se oye mal en las demás. «Rápida» es la menos exacta con
los golpes: con saltos de −10 semitonos o más se desvían hasta 24 ms.

### 4.6. Guardar y restaurar

1. Pulsa **Guardar el audio transportado…** y elige una carpeta.
2. Abre el archivo con otro programa.
3. En la aplicación, pulsa **Restaurar el original**.

**Resultado esperado:** propone un nombre como `Canción (+2).wav`, y el archivo suena entero y en el tono
nuevo. Al restaurar, el tono vuelve a 0 y se oye el original.

### 4.7. Una canción larga

1. Repite 4.1, 4.3 y 4.4 con una de 10 minutos o más.

**Resultado esperado:** funciona igual, aunque tarda más. Apunta los minutos que dura, lo que tarda y
si el equipo va lento.

### 4.8. Tu canción en el vídeo

1. Abre una canción tuya, cambia el **Título del vídeo** y transpórtala a +2.
2. Exporta un vídeo con **Transportada** elegida y otro con **Original**.
3. Pulsa **Abrir la demostración** mientras suena tu canción.

**Resultado esperado:** se ven los tubos y el título, todavía sin notas que caigan. Cada vídeo dura lo que
la canción más dos segundos y lleva el sonido elegido, entero hasta el final. Al abrir la demostración, tu
canción se calla y la sustituye.

### 4.9. El ritmo de tu canción

Marcándolo a mano, sin contar con el que se detecta (4.18). Con una canción de tempo fijo, mejor grabada con metrónomo o
hecha por ordenador:

1. En «Ritmo», elige el compás, pulsa **Reproducir** y ve pulsando **Marcar el ritmo** con cada pulso,
   unas 16 veces.
2. Pausa, haz clic en la onda donde empieza el primer compás, pulsa **Acercar** varias veces y afina con
   las flechas del teclado. Pulsa **El compás 1 empieza aquí**.
3. Busca el principio de otro compás antes del punto que dice el mensaje y pulsa **Aquí empieza otro
   compás**. Repítelo cerca del final.
4. Activa el **Metrónomo** y escucha el principio, la mitad y el final.

**Resultado esperado:** sale «Tempo ajustado», el metrónomo coincide con la música en toda la canción y
en la vista previa las líneas llegan a los tubos con cada pulso. Si se va separando poco a poco, apunta
la canción: puede que no tenga un tempo fijo.

### 4.10. Las notas de tu canción

Con el ritmo ya marcado:

1. En «Notas», haz clic en un hueco para poner una nota. Arrástrala, y arrastra su final para alargarla.
2. Escribe un trozo de la melodía. Pulsa **Reproducir** y mira cómo el cursor sigue a la música.
3. Con **Mayúsculas** y arrastrando, elige varias notas. Cópialas y pégalas más adelante.
4. Pulsa **Deshacer** hasta el principio y **Rehacer** hasta el final.
5. Pon una nota fuera de las filas de colores.
6. Repite el paso 1 solo con el teclado: flechas, Intro, y Mayúsculas con las flechas.
7. Reproduce con **Solo la canción**, **Solo las notas** y **Las dos**, y cambia también mientras suena.
8. Exporta el vídeo.

**Resultado esperado:** cada cambio se ve enseguida en la vista previa. Al rehacer vuelven las mismas
notas. La nota sin tubo sale gris y con el borde a trazos, y se avisa de que no saldrá en el vídeo. En
el vídeo, cada bloque llega a su tubo con la música, y se oye la canción sin las notas.

### 4.11. Sacar una melodía de oído

1. En «Notas», pulsa varias teclas del piano de la izquierda, y arrastra por ellas.
2. Arrastra por los números de arriba para elegir uno o dos compases, y reproduce.
3. Elige **50 %** y espera a que termine la barra. Después, **75 %** y **100 %**.
4. Escribe lo que oyes mientras se repite, y cambia el volumen de la canción y el de las notas.
5. Pulsa **Dejar de repetir** y exporta el vídeo.

**Resultado esperado:** el piano responde sin retraso apreciable. El trozo se repite sin chasquidos ni
saltos. Más despacio, la canción suena en el mismo tono y las notas siguen con ella. Al volver a una
velocidad ya usada, no tarda. El vídeo sale entero, a la velocidad normal y sin el sonido de las notas.

### 4.12. Guardar y recuperar

1. Escribe unas notas, cambia el tono y pulsa **Guardar…**. Elige una carpeta.
2. Pulsa **Abrir la demostración** y después **Abrir proyecto…**, y elige el archivo.
3. Cambia algo y cierra la ventana con la X. Pulsa **Cancelar**.
4. Espera 30 segundos. En el Administrador de tareas, elige «Tubos al compás» y **Finalizar tarea**.
5. Abre la aplicación y pulsa **Recuperar**.
6. Copia el archivo `.tubos` a otro equipo que tenga la aplicación y ábrelo.

**Resultado esperado:** al abrirlo está todo como lo dejaste: la canción, el tono, las notas, los tubos y el
fondo. Al cerrar pregunta si quieres guardar. Lo recuperado tiene el último cambio.

### 4.13. Notas sin tubo

1. Con una canción y su ritmo, pon varias notas en filas sin color, por ejemplo en Fa♯4 y Do♯5.
2. Mira lo que dice bajo el piano roll y pulsa **Cambiar al mejor tono**. Reproduce con **Las dos**.
3. Vuelve al tono 0 en **Cuántas notas caben en cada tono**. Pulsa **Elegir las que no tienen tubo** y
   **Bajar una octava**. Después, deshaz.
4. Pulsa **Añadir los tubos que faltan**. En **Tubos**, prueba **Añadir sostenidos** y las octavas, y quita alguno
   en **Elegir tubo a tubo**.
5. Con 13 tubos, exporta un vídeo y míralo a la distancia a la que lo verá la clase.

**Resultado esperado:** el mejor tono nunca deja más notas fuera que el de antes, y la canción y las notas siguen
sonando juntas. Los tubos nuevos salen en la vista previa y en el vídeo, y sus nombres se leen.

### 4.14. Grabar tocando

Usa altavoces o auriculares con cable.

1. Con una canción y su ritmo, haz clic en el piano roll y toca con las teclas **A**, **S**, **D**, **F**. Después
   pulsa **X** y **Z** para cambiar de octava.
2. Abre **Tocar y grabar con las teclas del ordenador**, pulsa **Medir el retraso** y sigue los clics con la barra
   espaciadora. Apunta los milisegundos que salen.
3. Elige en **Ajustar a** la nota más corta de la melodía y pulsa **Grabar tocando**. Toca unos compases y termina
   con la barra espaciadora.
4. Reproduce con **Las dos**. Después pulsa **Deshacer** una vez.
5. Pulsa **Repetir un trozo** y graba: toca una parte de la melodía en cada vuelta. Repítelo al 50 %.

**Resultado esperado:** suena cada tecla sin retraso molesto. Se cuenta un compás antes de empezar. Las notas quedan
donde las has tocado, también al repetir y al 50 %, y «Deshacer» quita la toma entera de una vez.

### 4.15. Llevar las notas a otro programa y traerlas

Hace falta un programa que abra archivos MIDI, como MuseScore, que es gratuito.

1. Con una canción, su ritmo y unas notas escritas, pon también una nota antes del compás 1. Pulsa
   **Exportar MIDI…** y elige una carpeta.
2. Abre el `.mid` en el otro programa y reprodúcelo.
3. Vuelve a la aplicación, pulsa **Importar MIDI…**, elige el mismo archivo y pulsa **Sustituir**. Después,
   **Deshacer**.
4. Cambia algo en el otro programa, expórtalo como MIDI e impórtalo con **Añadir**.
5. Importa un MIDI de internet con varias pistas y elige la de la melodía. Mira lo que dice a la derecha antes
   de aceptar.
6. Cambia el nombre de una foto por `foto.mid` e intenta importarla.

**Resultado esperado:** en el otro programa salen las mismas notas, a la altura a la que las oías, con el tempo y el
compás de tu canción. Si había notas antes del compás 1, el archivo empieza uno o más compases antes. Al importarlo
aquí, todo vuelve a su sitio, y «Deshacer» lo quita de una vez. Las notas de otros archivos empiezan en el compás 1 y
van a tu tempo. Si algo se queda fuera, dice cuántas notas son y por qué. La foto da un mensaje y tus notas no cambian.

### 4.16. Poner una imagen de fondo

1. Con una canción abierta y unas notas escritas, pulsa **Elegir imagen…** en **Ajustes** y elige una foto tuya.
   Prueba una hecha con el móvil en vertical.
2. Prueba con una foto muy clara, otra muy oscura y otra con mucha gente o muchas hojas. En cada una, mira si se
   leen el título, las líneas y los tubos, con el fondo **Oscuro** y con el **Blanco**.
3. Mueve **Oscurecer la imagen** (con el fondo blanco se llama **Aclarar la imagen**).
4. Exporta el vídeo y, mientras se crea, pulsa **Quitar imagen**. Ábrelo y compáralo con lo que veías.
5. Vuelve a poner la imagen, guarda el proyecto y cierra la aplicación. Cambia de sitio la foto y abre el proyecto.
6. Con el proyecto abierto, elige otra canción.
7. Cambia el nombre de una canción por `foto.jpg` e intenta ponerla de fondo.

**Resultado esperado:** la foto sale derecha, llena el cuadro sin deformarse y se recorta lo que sobra. Se lee todo sin
tocar nada, o subiendo un poco el control. El vídeo lleva la imagen que había al empezar, igual que en la vista previa.
El proyecto se abre con la misma imagen y el mismo ajuste, aunque la foto ya no esté. La otra canción sale sin imagen.
La canción disfrazada de foto da un mensaje y no cambia nada.

### 4.17. Un vídeo tuyo, de principio a fin

**Esta prueba decide si se aprueba la fase 1.** Con la aplicación instalada desde el MSI y una canción que quieras usar en
clase:

1. Sigue la [guía](GUIA.md) del paso 1 al 6: canción, ritmo, notas, tono, imagen y guardar. Mide cuánto tardas.
2. Cierra la aplicación. Otro día, o después de un rato, ábrela y abre el proyecto.
3. Exporta el vídeo a 1080p y míralo entero, en la pantalla o el proyector de clase si puedes.
4. Apunta dónde has tenido que pararte a pensar, y lo que la guía no explica.

**Resultado esperado:** los bloques caen con la música desde el principio hasta el final, salen todas las notas, se lee todo
desde el fondo de la clase y el vídeo sirve para tocar con él sin retocarlo en otro programa.

### 4.18. El ritmo que se detecta

Con cinco o seis canciones tuyas de estilos distintos. Que haya alguna grabada en directo y alguna a 3/4:

1. Abre cada una y lee lo que pone en «Ritmo». Apunta el tempo.
2. Activa el metrónomo y escucha el principio, la mitad y el final.
3. Si no encaja, prueba **Mitad de tempo**, **Doble de tempo** y **Compás 1 un pulso antes** o **después**.
4. Pulsa **Volver al ritmo detectado**.

**Resultado esperado:** con las canciones de tempo fijo, el metrónomo coincide de principio a fin, como mucho tras pulsar
esos botones. Con las que no lo tienen, pone que el tempo parece cambiar y no da ninguno.

**Apunta las que fallen**, con el tempo que ha salido y el que es: las pruebas automáticas usan canciones inventadas, y esto
solo se puede saber con música de verdad.

## 5. Cerrar, actualizar y desinstalar

### 5.1. Cerrar a mitad

1. Cierra la ventana mientras se transporta una canción o se exporta un vídeo.
2. Abre el Administrador de tareas.

**Resultado esperado:** no quedan `TubosAlCompas`, `ffmpeg` ni `rubberband`. La aplicación se vuelve a
abrir con normalidad.

### 5.2. Actualizar

1. Sin desinstalar, instala otro MSI más reciente, o el mismo otra vez.
2. Abre **Configuración**, **Aplicaciones**, **Aplicaciones instaladas** y busca «Tubos».

3. Repítelo con la aplicación abierta.

**Resultado esperado:** aparece una sola vez y la aplicación funciona. Con ella abierta, Windows pregunta
si la cierra: deja elegido lo que propone, pulsa **Aceptar**, y la actualización termina sola. La
aplicación se cierra y hay que volver a abrirla.

### 5.3. Desinstalar

1. Cierra la aplicación y, en esa misma pantalla, desinstálala.
2. Pega en la barra del Explorador `%LOCALAPPDATA%\Programs\TubosAlCompas` y después
   `%LOCALAPPDATA%\TubosAlCompas`.

**Resultado esperado:** no existe ninguna de las dos carpetas ni el acceso del menú Inicio. **Los vídeos y
audios que hayas guardado siguen en su sitio.** Al desinstalar se borran los archivos temporales y
el registro de fallos, que no sirven sin la aplicación. Al actualizar no se borran.

### 5.4. Sin WebView2

Solo si tienes un equipo o una máquina virtual sin WebView2, porque Windows 11 ya lo trae.

**Resultado esperado:** al abrir la aplicación, un mensaje dice que falta WebView2 y ofrece descargarlo.
Después de instalarlo, se abre bien.

## Si algo falla

El registro de fallos está en `%LOCALAPPDATA%\TubosAlCompas\tubos.log`. Pega esa ruta en la barra del
Explorador para abrirlo. Cópialo **antes de desinstalar**, porque entonces se borra. Puede contener
rutas de tu equipo: míralo antes de enviarlo a alguien.
