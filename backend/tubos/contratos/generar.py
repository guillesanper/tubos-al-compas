"""Genera los tipos de TypeScript a partir de los modelos y del puente.

Uso: uv run python -m tubos.contratos.generar
"""

import inspect
from pathlib import Path
from typing import Any, get_type_hints

from pydantic import BaseModel
from pydantic.json_schema import models_json_schema

from tubos import contratos
from tubos.api.puente import Puente
from tubos.rutas import raiz

DESTINO = Path("frontend/src/puente/contratos.ts")

CABECERA = """\
// Archivo generado. No editar a mano.
// Se crea con: uv run python -m tubos.contratos.generar

export type Respuesta<T> =
  | { ok: true; datos: T; error: null }
  | { ok: false; datos: null; error: ErrorApi };
"""

_SIMPLES = {
    "string": "string",
    "integer": "number",
    "number": "number",
    "boolean": "boolean",
    "null": "null",
}
_PARAMETROS = {str: "string", int: "number", float: "number", bool: "boolean"}


def _tipo(esquema: dict[str, Any]) -> str:
    if "$ref" in esquema:
        return esquema["$ref"].rsplit("/", 1)[-1]
    if "anyOf" in esquema:
        return " | ".join(_tipo(opcion) for opcion in esquema["anyOf"])
    if "enum" in esquema:
        return " | ".join(f'"{valor}"' for valor in esquema["enum"])
    tipo = esquema.get("type")
    if tipo is None:
        return "unknown"
    if tipo == "array":
        return f"Array<{_tipo(esquema['items'])}>"
    if tipo in _SIMPLES:
        return _SIMPLES[tipo]
    raise ValueError(f"El generador no sabe convertir este esquema: {esquema}")


def _declaracion(nombre: str, esquema: dict[str, Any]) -> str:
    if "properties" not in esquema:
        return f"export type {nombre} = {_tipo(esquema)};\n"
    campos = "".join(f"  {campo}: {_tipo(t)};\n" for campo, t in esquema["properties"].items())
    return f"export interface {nombre} {{\n{campos}}}\n"


def _parametro(tipo: type) -> str:
    return tipo.__name__ if issubclass(tipo, BaseModel) else _PARAMETROS[tipo]


def _interfaz_del_puente() -> str:
    lineas = []
    for nombre, metodo in inspect.getmembers(Puente, inspect.isfunction):
        if nombre.startswith("_"):
            continue
        tipos = get_type_hints(metodo)
        devuelto = tipos.pop("return").__name__
        argumentos = ", ".join(f"{n}: {_parametro(t)}" for n, t in tipos.items())
        lineas.append(f"  {nombre}({argumentos}): Promise<Respuesta<{devuelto}>>;\n")
    return f"export interface ApiPuente {{\n{''.join(lineas)}}}\n"


def generar() -> str:
    modelos = [
        clase
        for nombre in contratos.__all__
        if issubclass(clase := getattr(contratos, nombre), BaseModel)
    ]
    _, esquema = models_json_schema([(m, "serialization") for m in modelos])
    declaraciones = [_declaracion(n, e) for n, e in sorted(esquema["$defs"].items())]
    return "\n".join([CABECERA, *declaraciones, _interfaz_del_puente()])


if __name__ == "__main__":
    (raiz() / DESTINO).write_text(generar(), encoding="utf-8", newline="\n")
    print(f"Tipos escritos en {DESTINO}")
