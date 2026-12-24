"""Errores que se muestran al usuario."""


class ErrorTubos(Exception):
    """Error previsto: dice qué ha pasado y cómo resolverlo."""

    def __init__(self, codigo: str, mensaje: str, solucion: str) -> None:
        super().__init__(f"{mensaje} {solucion}")
        self.codigo = codigo
        self.mensaje = mensaje
        self.solucion = solucion
