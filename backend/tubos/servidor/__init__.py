"""Servidor local que entrega la interfaz y los archivos multimedia."""

from tubos.servidor.entradas import EntradaFotogramas
from tubos.servidor.medios import Medios
from tubos.servidor.registro import RegistroArchivos
from tubos.servidor.servidor import ServidorLocal

__all__ = ["EntradaFotogramas", "Medios", "RegistroArchivos", "ServidorLocal"]
