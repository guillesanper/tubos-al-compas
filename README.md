# Tubos al compás

Aplicación de escritorio para Windows 11 que crea vídeos *play along* para
Boomwhackers: carga una canción, la transporta, genera o edita un acompañamiento
y exporta un vídeo sincronizado. Funciona sin conexión y sin cuentas.

**Estado:** fases 0 y 1 construidas. Falta la prueba final del autor. Abre una canción propia o la de demostración, la
transporta, la reproduce con los tubos y la exporta en MP4 con su audio. En las canciones propias
se detecta el ritmo, o se marca a mano, y se escriben las notas en un piano roll, que también se importan y se exportan en
MIDI. Admite una imagen de fondo y guarda proyectos. Tiene un instalador para Windows, sin versión publicada todavía.

## Preparar el equipo

Hacen falta [Node.js](https://nodejs.org) 22.12 o posterior y
[uv](https://docs.astral.sh/uv/), que instala Python 3.12 si no está:

```powershell
winget install OpenJS.NodeJS.LTS astral-sh.uv
```

Desde la carpeta del proyecto, una sola vez:

```powershell
powershell -ExecutionPolicy Bypass -File preparar.ps1
```

## Abrir la aplicación

```powershell
uv run tubos
```

## Más información

- [Guía de uso](docs/GUIA.md): cómo hacer un vídeo, paso a paso.
- [Desarrollo](docs/DESARROLLO.md): comandos, estructura, decisiones y reglas.
- [Plan de la fase 0](docs/PLAN_FASE_0.md) y [plan de la fase 1](docs/PLAN_FASE_1.md).
- [Pruebas manuales](docs/PRUEBAS_MANUALES.md): cómo instalarla y qué comprobar en Windows.
- [Fases de trabajo](docs/FASES.md): reparto y estado.

## Licencia

[GPL-3.0](LICENSE). Boomwhackers es una marca de su propietario; este proyecto
no tiene relación con él.
