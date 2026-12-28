# Guía de uso

Cómo hacer un vídeo con una canción tuya, desde cero. La primera vez, prueba con una canción corta y de ritmo
muy marcado. Para instalar la aplicación, mira el apartado 1 de las [pruebas manuales](PRUEBAS_MANUALES.md).

La pantalla se recorre de arriba abajo, en el mismo orden que estos pasos. No hace falta terminar en un día.

## 1. Crea el proyecto

Pulsa **Nuevo proyecto…** y rellena el formulario:

- **Nombre:** sale como título en el vídeo. Si lo dejas vacío, se usa el de la canción.
- **Canción:** un archivo MP3, WAV, FLAC u OGG. El original no se modifica nunca.
- **Compás:** si no lo sabes, deja 4/4.

Pulsa **Crear proyecto**. El nombre se cambia después en **Título del vídeo**.

Para ver antes cómo queda un vídeo terminado, pulsa **Abrir la demostración**.

## 2. Comprueba el ritmo

De este paso depende que los bloques caigan a tiempo. Merece la pena hacerlo con calma.

Al abrir la canción, la aplicación busca el tempo y dónde empieza el compás 1. Si pone «Ritmo detectado»:

1. Si te equivocaste de **Compás** al crear el proyecto, cámbialo.
2. Activa el **Metrónomo** y pulsa **Reproducir**. El primer tiempo de cada compás suena más agudo.
3. Si va demasiado deprisa o despacio, pulsa **Mitad de tempo** o **Doble de tempo**.
4. Si va bien pero el golpe agudo cae en otro tiempo, pulsa **Compás 1 un pulso antes** o **un pulso después** las
   veces que haga falta.
5. Escucha también el final. Si encaja, pasa a las notas.

### Si no encaja, márcalo tú

1. Elige el **Compás**.
2. Pulsa **Reproducir** y ve pulsando **Marcar el ritmo** con cada pulso, unas 16 veces. Si sabes el tempo,
   escríbelo en **Pulsos por minuto**.
3. Pausa y haz clic en la onda donde empieza el primer compás. Con **Acercar** y las flechas del teclado se
   afina. Pulsa **El compás 1 empieza aquí**.
4. Haz lo mismo con el principio de otro compás más adelante y pulsa **Aquí empieza otro compás**. El mensaje dice
   hasta dónde puedes ir. Repítelo cerca del final, hasta que ponga «Tempo ajustado».
5. Activa el **Metrónomo** y escucha el principio y el final.

Si el metrónomo se separa poco a poco, la canción no tiene un tempo fijo, y la aplicación no puede seguirla.
Suele pasar con grabaciones en directo. Al abrirlas avisa de que el tempo parece cambiar.

## 3. Escribe las notas

Los bloques que caen son las notas que pongas en la cuadrícula. Las filas de colores son tus tubos. Se ve el trozo donde
está el cursor: después de marcar el ritmo, vuelve al principio de la canción.

- **Con el ratón:** clic en un hueco pone una nota, arrastrarla la mueve y el botón derecho la borra.
- **Tocando:** haz clic en la cuadrícula, pulsa **Grabar tocando** y usa las teclas del ordenador. De la A a la Ñ son
  las teclas blancas. La primera vez, abre **Tocar y grabar con las teclas del ordenador** y pulsa **Medir el retraso**.
- **Desde otro programa:** **Importar MIDI…**

Para sacar una melodía de oído, arrastra por los números de los compases y ese trozo se repetirá. A **50 %** suena más
lento, en el mismo tono. Con **Las dos** oyes la canción y tus notas juntas.

Lo que se repite no hay que escribirlo dos veces: elige las notas con **Mayúsculas** y arrastrando, y pulsa
**Duplicar**. Si te equivocas, pulsa **Deshacer**.

## 4. Haz que quepa en tus tubos

Las notas sin tubo salen en gris y no aparecen en el vídeo. Debajo de la cuadrícula se dice cuántas son. Tienes tres
arreglos:

- **Cambiar al mejor tono:** mueve a la vez la canción y las notas. Es lo primero que conviene probar.
- **Elegir las que no tienen tubo** y después **Bajar una octava** o **Subir una octava**.
- **Añadir los tubos que faltan**, si los tienes en clase.

## 5. Ajusta el vídeo

Mira el resultado en la vista previa. En **Ajustes**:

- **Fondo:** oscuro o blanco. Con **Elegir imagen…** pones una foto detrás, y si no se lee bien el título, sube el
  control que hay debajo.
- **Anticipación:** cuánto tarda en caer cada bloque. Con alumnos pequeños conviene subirla.
- **Latencia:** solo cambia lo que ves aquí, no el vídeo. Con altavoces de cable suele bastar con 0.

En **Tubos** se cambian los nombres y los colores.

## 6. Guarda el proyecto

Pulsa **Guardar…**, o Ctrl y S. El archivo `.tubos` lleva dentro la canción, las notas y la imagen: puedes copiarlo a
otro equipo. Si la aplicación se cierra mal, al volver a abrirla ofrece **Recuperar** lo que no se guardó.

## 7. Exporta el vídeo

Elige **1080p** y pulsa **Exportar vídeo…**. Sale un MP4 con la canción que se oye en ese momento, original o
transportada, y sin el sonido de las notas. Míralo entero antes de llevarlo a clase.

El proyecto y el vídeo son archivos distintos: guarda también el proyecto si vas a querer cambiar algo.

## Si algo no va bien

| Qué pasa | Qué hacer |
|---|---|
| Los bloques van bien al principio y mal al final | El tempo no es exacto: repite el paso 2 marcando un compás cerca del final |
| Todos los bloques llegan antes o después, también en el vídeo | Vuelve a marcar dónde empieza el compás 1 |
| Solo pasa en la vista previa, y el vídeo está bien | Cambia la **Latencia**. Los altavoces Bluetooth retrasan el sonido |
| Falta algún bloque en el vídeo | Esa nota no tiene tubo: paso 4 |
| Al grabar tocando, las notas quedan tarde | **Medir el retraso**, y usa altavoces con cable |
| Otra cosa | El registro de fallos está en `%LOCALAPPDATA%\TubosAlCompas\tubos.log` |
