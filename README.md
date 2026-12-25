# Tubos al compás

Aplicación de escritorio para Windows 11 que crea vídeos *play along* para
Boomwhackers: carga una canción, la transporta, genera o edita un acompañamiento
y exporta un vídeo sincronizado. Funciona sin conexión y sin cuentas.

**Estado:** fase 0, bloque 4 (transporte). Reproduce una canción de demostración, la
exporta en MP4 con su audio e importa canciones, que aún no se transportan.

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
- [Plan de la fase 0](docs/PLAN_FASE_0.md).
- [Fases de trabajo](docs/FASES.md): reparto y estado.

## Licencia

[GPL-3.0](LICENSE). Boomwhackers es una marca de su propietario; este proyecto
no tiene relación con él.
