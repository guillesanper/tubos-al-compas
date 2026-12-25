# Tubos al compás

Aplicación de escritorio para Windows 11 que crea vídeos *play along* para
Boomwhackers: carga una canción, la transporta, genera o edita un acompañamiento
y exporta un vídeo sincronizado. Funciona sin conexión y sin cuentas.

**Estado:** fase 0 construida y probada, pendiente de que el autor la apruebe. Reproduce una canción de
demostración, la exporta en MP4 con su audio, y transporta canciones propias, que se pueden
comparar con el original y guardar. Tiene un instalador para Windows, sin versión publicada
todavía. Una canción propia aún no se puede usar en la animación ni en el vídeo.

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

- [Desarrollo](docs/DESARROLLO.md): comandos, estructura, decisiones y reglas.
- [Plan de la fase 0](docs/PLAN_FASE_0.md) y [plan de la fase 1](docs/PLAN_FASE_1.md), sin empezar.
- [Pruebas manuales](docs/PRUEBAS_MANUALES.md): cómo instalarla y qué comprobar en Windows.
- [Fases de trabajo](docs/FASES.md): reparto y estado.

## Licencia

[GPL-3.0](LICENSE). Boomwhackers es una marca de su propietario; este proyecto
no tiene relación con él.
