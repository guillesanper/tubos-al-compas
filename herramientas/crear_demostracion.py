"""Crea el audio y la escena de la demostración para escucharlos y revisarlos.

Uso: uv run python herramientas/crear_demostracion.py
"""

from pathlib import Path

from tubos.audio.demostracion import crear_audio, crear_escena

# Git ignora esta carpeta: el audio no se sube.
DESTINO = Path(__file__).parents[1] / "build" / "demostracion"


def main() -> None:
    DESTINO.mkdir(parents=True, exist_ok=True)
    crear_audio(DESTINO / "demostracion.wav")
    escena = crear_escena().model_dump_json()
    (DESTINO / "escena.json").write_text(escena + "\n", encoding="utf-8", newline="\n")
    print(f"Demostración creada en {DESTINO}")


if __name__ == "__main__":
    main()
