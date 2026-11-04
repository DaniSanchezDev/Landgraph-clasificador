
from mcp.server.fastmcp import FastMCP

import os
import shutil


# ==================================================
# 1. CONFIGURACIÓN
# ==================================================

HOST = "127.0.0.1"
PORT = 8000

# Directorio donde se encuentra este archivo.
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Directorios de trabajo.
DOCUMENTOS_DIR = os.path.join(BASE_DIR, "documentos")

DESCARGAS_DIR = os.path.join(DOCUMENTOS_DIR, "descargas")
RECEPCION_DIR = os.path.join(DOCUMENTOS_DIR, "recepcion")
TEMAS_DIR = os.path.join(DOCUMENTOS_DIR, "temas")

# Temas permitidos para clasificar los documentos.
TEMAS = [
    "programacion",
    "inteligencia_artificial",
    "bases_de_datos",
    "deportes",
    "finanzas",
    "otros"
]

# Crear los directorios si no existen.
os.makedirs(DESCARGAS_DIR, exist_ok=True)
os.makedirs(RECEPCION_DIR, exist_ok=True)
os.makedirs(TEMAS_DIR, exist_ok=True)

# Crear el servidor MCP.
mcp = FastMCP(
    "Gestor de Documentos",
    host=HOST,
    port=PORT
)


# ==================================================
# 2. FUNCIONES AUXILIARES
# ==================================================

def obtener_ruta_segura(directorio, nombre_archivo):
    """
    Comprueba que el nombre del archivo es válido
    y que su ruta pertenece al directorio indicado.
    """

    if not nombre_archivo:
        raise ValueError("El nombre del archivo está vacío.")

    # No permitir rutas introducidas por el usuario.
    if os.path.basename(nombre_archivo) != nombre_archivo:
        raise ValueError("Nombre de archivo no válido.")

    # Solo permitimos archivos de texto.
    if not nombre_archivo.endswith(".txt"):
        raise ValueError("Solo se permiten archivos .txt.")

    base = os.path.realpath(directorio)

    ruta = os.path.realpath(
        os.path.join(base, nombre_archivo)
    )

    # Comprobar que el archivo está dentro del directorio.
    if os.path.commonpath([base, ruta]) != base:
        raise ValueError("Acceso fuera del directorio permitido.")

    return ruta


def obtener_tema_valido(tema):
    """
    Comprueba que el tema pertenece a la lista permitida.
    """

    if tema not in TEMAS:
        raise ValueError(
            f"Tema no válido. Temas disponibles: {', '.join(TEMAS)}"
        )

    return tema


# ==================================================
# 3. COPIAR ARCHIVOS A RECEPCIÓN
# ==================================================

@mcp.tool()
def copiar_archivo(nombre_archivo: str) -> str:
    """
    Copia un archivo de texto desde descargas a recepción.
    """

    try:
        origen = obtener_ruta_segura(
            DESCARGAS_DIR,
            nombre_archivo
        )

        destino = obtener_ruta_segura(
            RECEPCION_DIR,
            nombre_archivo
        )

        if not os.path.isfile(origen):
            return f"Error: el archivo '{nombre_archivo}' no existe en descargas."

        if os.path.exists(destino):
            return f"Error: el archivo '{nombre_archivo}' ya existe en recepción."

        shutil.copy2(origen, destino)

        return f"Archivo '{nombre_archivo}' copiado correctamente a recepción."

    except Exception as e:
        return f"Error al copiar el archivo: {str(e)}"


# ==================================================
# 4. LISTAR ARCHIVOS DE RECEPCIÓN
# ==================================================

@mcp.tool()
def listar_archivos_recepcion() -> str:
    """
    Devuelve los archivos pendientes de clasificación.
    """

    try:
        archivos = sorted(
            archivo
            for archivo in os.listdir(RECEPCION_DIR)
            if archivo.endswith(".txt")
            and os.path.isfile(
                os.path.join(RECEPCION_DIR, archivo)
            )
        )

        if not archivos:
            return "No hay archivos pendientes en recepción."

        return "\n".join(archivos)

    except Exception as e:
        return f"Error al listar recepción: {str(e)}"


# ==================================================
# 5. LEER UN ARCHIVO DE RECEPCIÓN
# ==================================================

@mcp.tool()
def leer_archivo(nombre_archivo: str) -> str:
    """
    Lee el contenido de un archivo de texto de recepción.
    """

    try:
        ruta = obtener_ruta_segura(
            RECEPCION_DIR,
            nombre_archivo
        )

        if not os.path.isfile(ruta):
            return f"Error: el archivo '{nombre_archivo}' no existe en recepción."

        with open(ruta, "r", encoding="utf-8") as archivo:
            contenido = archivo.read()

        return contenido

    except Exception as e:
        return f"Error al leer el archivo: {str(e)}"


# ==================================================
# 6. CREAR ARCHIVOS DESDE TEXTO
# ==================================================

@mcp.tool()
def crear_archivo(nombre_archivo: str, contenido: str) -> str:
    """
    Crea un archivo de texto nuevo en recepción.
    """

    try:

        # Añadir la extensión si no se ha indicado.
        if not nombre_archivo.endswith(".txt"):
            nombre_archivo += ".txt"

        ruta = obtener_ruta_segura(
            RECEPCION_DIR,
            nombre_archivo
        )

        if os.path.exists(ruta):
            return f"Error: el archivo '{nombre_archivo}' ya existe."

        with open(ruta, "w", encoding="utf-8") as archivo:
            archivo.write(contenido)

        return f"Archivo '{nombre_archivo}' creado correctamente en recepción."

    except Exception as e:
        return f"Error al crear el archivo: {str(e)}"


# ==================================================
# 7. MOVER ARCHIVOS A SU CARPETA TEMÁTICA
# ==================================================

@mcp.tool()
def mover_archivo(nombre_archivo: str, tema: str) -> str:
    """
    Mueve un archivo desde recepción a su carpeta temática.
    Crea la carpeta si todavía no existe.
    """

    try:

        # Comprobar que el tema está permitido.
        tema = obtener_tema_valido(tema)

        origen = obtener_ruta_segura(
            RECEPCION_DIR,
            nombre_archivo
        )

        # Crear la carpeta del tema si no existe.
        carpeta_tema = os.path.join(TEMAS_DIR, tema)

        os.makedirs(carpeta_tema, exist_ok=True)

        destino = obtener_ruta_segura(
            carpeta_tema,
            nombre_archivo
        )

        if not os.path.isfile(origen):
            return f"Error: el archivo '{nombre_archivo}' no existe en recepción."

        if os.path.exists(destino):
            return f"Error: el archivo '{nombre_archivo}' ya existe en {tema}."

        shutil.move(origen, destino)

        return f"Archivo '{nombre_archivo}' movido correctamente a '{tema}'."

    except Exception as e:
        return f"Error al mover el archivo: {str(e)}"


# ==================================================
# 8. LISTAR ARCHIVOS DE UN TEMA
# ==================================================

@mcp.tool()
def listar_archivos_tema(tema: str) -> str:
    """
    Lista los documentos que pertenecen a una categoría.
    """

    try:

        tema = obtener_tema_valido(tema)

        carpeta_tema = os.path.join(TEMAS_DIR, tema)

        if not os.path.isdir(carpeta_tema):
            return f"No existe todavía la carpeta '{tema}'."

        archivos = sorted(
            archivo
            for archivo in os.listdir(carpeta_tema)
            if archivo.endswith(".txt")
            and os.path.isfile(
                os.path.join(carpeta_tema, archivo)
            )
        )

        if not archivos:
            return f"No hay documentos en la categoría '{tema}'."

        return "\n".join(archivos)

    except Exception as e:
        return f"Error al listar la categoría: {str(e)}"


# ==================================================
# 9. INICIAR SERVIDOR MCP
# ==================================================

if __name__ == "__main__":

    print(
        f"Servidor MCP escuchando en http://{HOST}:{PORT}/mcp"
    )

    mcp.run(transport="streamable-http")
