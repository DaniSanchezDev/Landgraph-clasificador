"""Servidor MCP: implementa todas las tools que usan los agentes."""

import os
import shutil

from mcp.server.fastmcp import FastMCP

from config import TEMAS

BASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "documentos")
DESCARGAS = os.path.join(BASE, "descargas")
RECEPCION = os.path.join(BASE, "recepcion")
TEMAS_DIR = os.path.join(BASE, "temas")

for carpeta in (DESCARGAS, RECEPCION, TEMAS_DIR):
    os.makedirs(carpeta, exist_ok=True)

# Ruta donde hosteamos el MCP y puerto
mcp = FastMCP("Gestor de Documentos", host="127.0.0.1", port=8000)


def nombre_txt(nombre: str) -> str:
    """Se queda solo con el nombre (sin rutas) y le añade .txt si falta."""
    nombre = os.path.basename(nombre.strip())
    return nombre if nombre.endswith(".txt") else nombre + ".txt"


#! Aqui están las TOOLS empleadas
@mcp.tool()
def copiar_archivo(nombre_archivo: str) -> str:
    """Copia un archivo de la carpeta descargas a la carpeta recepcion."""
    nombre = nombre_txt(nombre_archivo)
    origen = os.path.join(DESCARGAS, nombre)
    if not os.path.isfile(origen):
        return f"Error: '{nombre}' no existe en descargas."
    shutil.copy(origen, os.path.join(RECEPCION, nombre))
    return f"'{nombre}' copiado a recepcion."


@mcp.tool()
def crear_archivo(nombre_archivo: str, contenido: str) -> str:
    """Guarda un texto escrito por el usuario como archivo en recepcion."""
    nombre = nombre_txt(nombre_archivo)
    with open(os.path.join(RECEPCION, nombre), "w", encoding="utf-8") as f:
        f.write(contenido)
    return f"'{nombre}' creado en recepcion."


@mcp.tool()
def listar_archivos_recepcion() -> str:
    """Lista los archivos de recepcion pendientes de clasificar."""
    archivos = [a for a in os.listdir(RECEPCION) if a.endswith(".txt")]
    return "\n".join(archivos) or "No hay archivos en recepcion."


@mcp.tool()
def leer_archivo(nombre_archivo: str) -> str:
    """Devuelve el contenido de un archivo de recepcion."""
    ruta = os.path.join(RECEPCION, nombre_txt(nombre_archivo))
    if not os.path.isfile(ruta):
        return "Error: ese archivo no existe en recepcion."
    with open(ruta, encoding="utf-8") as f:
        return f.read()


@mcp.tool()
def mover_archivo(nombre_archivo: str, tema: str) -> str:
    """Mueve un archivo de recepcion a la carpeta de su tema (la crea si no existe)."""
    if tema not in TEMAS:
        return f"Error: tema no válido. Usa uno de: {', '.join(TEMAS)}"
    nombre = nombre_txt(nombre_archivo)
    origen = os.path.join(RECEPCION, nombre)
    if not os.path.isfile(origen):
        return f"Error: '{nombre}' no existe en recepcion."
    destino = os.path.join(TEMAS_DIR, tema)
    os.makedirs(destino, exist_ok=True)
    shutil.move(origen, os.path.join(destino, nombre))
    return f"'{nombre}' movido a la carpeta '{tema}'."


@mcp.tool()
def listar_archivos_tema(tema: str) -> str:
    """Lista los archivos guardados en la carpeta de un tema."""
    carpeta = os.path.join(TEMAS_DIR, tema)
    if tema not in TEMAS or not os.path.isdir(carpeta):
        return f"No hay archivos del tema '{tema}'."
    return "\n".join(os.listdir(carpeta)) or f"No hay archivos del tema '{tema}'."


if __name__ == "__main__":
    print("Servidor MCP en http://127.0.0.1:8000/mcp")
    mcp.run(transport="streamable-http")
