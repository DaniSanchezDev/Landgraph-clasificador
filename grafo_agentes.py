
import asyncio
import os

from typing import TypedDict, Annotated

from langchain_core.messages import (
    HumanMessage,
    SystemMessage
)

from langgraph.graph import (
    StateGraph,
    START,
    END
)

from langgraph.graph.message import add_messages
from langgraph.prebuilt import create_react_agent

from langchain_mcp_adapters.client import MultiServerMCPClient

from config import obtener_llm



#! 1. CONFIGURACIÓN

# Seleccionar el modelo sin modificar el código. Se puede cambiar mediante
# PROVEEDOR_LLM y MODELO_LLM en el archivo .env.
PROVEEDOR = os.getenv("PROVEEDOR_LLM", "gemini")
MODELO = os.getenv("MODELO_LLM", "gemini-3.5-flash-lite")


llm = obtener_llm(PROVEEDOR, MODELO)


# Temas permitidos para clasificar los documentos.
TEMAS = [
    "programacion",
    "inteligencia_artificial",
    "bases_de_datos",
    "deportes",
    "finanzas",
    "otros"
]


#! 2. ESTADO DEL GRAFO

class AgentState(TypedDict):
    messages: Annotated[list, add_messages]
    next_agent: str


def obtener_texto_mensaje(mensaje) -> str:
    """Extrae texto de mensajes con contenido simple o por bloques.

    Algunos modelos, como versiones recientes de Gemini, devuelven
    ``content`` como una lista de bloques en lugar de como una cadena.
    """
    contenido = mensaje.content

    if isinstance(contenido, str):
        return contenido

    if isinstance(contenido, list):
        partes = []

        for bloque in contenido:
            if isinstance(bloque, str):
                partes.append(bloque)
            elif isinstance(bloque, dict) and isinstance(bloque.get("text"), str):
                partes.append(bloque["text"])

        return "".join(partes)

    return str(contenido)


def ultimo_mensaje_usuario(state: AgentState) -> HumanMessage:
    """Devuelve solo la petición actual del usuario."""
    for mensaje in reversed(state["messages"]):
        if isinstance(mensaje, HumanMessage):
            return mensaje

    raise ValueError("No se encontró ninguna petición del usuario.")


#? ENRUTADOR

def nodo_enrutador(state: AgentState):

    # Obtener el último mensaje del usuario.
    mensaje_usuario = ultimo_mensaje_usuario(state).content

    prompt = f"""
    Eres un enrutador de un gestor de documentos.

    Debes decidir qué agente debe atender la petición.

    Los agentes disponibles son:

    - recepcion: copiar archivos desde descargas o guardar
      textos nuevos en recepción.

    - clasificador: clasificar y organizar los archivos
      pendientes según su contenido.

    - listado: consultar los archivos que existen en
      una categoría temática.

    Devuelve únicamente uno de estos nombres:
    recepcion, clasificador, listado.

    Petición del usuario:
    {mensaje_usuario}
    """

    respuesta = llm.invoke(prompt)

    destino = obtener_texto_mensaje(respuesta).strip().lower()

    # Comprobar que la respuesta es válida.
    if destino not in ["recepcion", "clasificador", "listado"]:
        destino = "recepcion"

    print(f"\nAgente seleccionado: {destino}")

    return {"next_agent": destino}


def leer_decision(state: AgentState):
    return state["next_agent"]


#! Creamos los agentes

async def crear_grafo():

    # Conectar con el servidor MCP.
    client = MultiServerMCPClient({
        "gestor_documentos": {
            "transport": "streamable_http",
            "url": "http://127.0.0.1:8000/mcp"
        }
    })

    # Obtener todas las herramientas del servidor.
    tools = await client.get_tools()

    print("\nHerramientas MCP disponibles:")

    for tool in tools:
        print("-", tool.name)

    # Buscar herramientas por nombre.
    # También admite nombres con prefijo del servidor MCP.
    def obtener_herramientas(nombres):

        herramientas = []

        for nombre in nombres:

            herramienta = next(
                (
                    tool for tool in tools
                    if tool.name == nombre
                    or tool.name.endswith("_" + nombre)
                ),
                None
            )

            if herramienta is None:
                raise ValueError(
                    f"No se encontró la herramienta MCP: {nombre}"
                )

            herramientas.append(herramienta)

        return herramientas


    # ----------------------------------------------
    # AGENTE DE RECEPCIÓN
    # ----------------------------------------------

    tools_recepcion = obtener_herramientas([
        "copiar_archivo",
        "crear_archivo"
    ])

    agente_recepcion = create_react_agent(
        llm,
        tools=tools_recepcion
    )


    # ----------------------------------------------
    # AGENTE CLASIFICADOR
    # ----------------------------------------------

    tools_clasificador = obtener_herramientas([
        "listar_archivos_recepcion",
        "leer_archivo",
        "mover_archivo"
    ])

    agente_clasificador = create_react_agent(
        llm,
        tools=tools_clasificador
    )


    # ----------------------------------------------
    # AGENTE DE LISTADO
    # ----------------------------------------------

    tools_listado = obtener_herramientas([
        "listar_archivos_tema",
        "listar_archivos_recepcion"

    ])

    agente_listado = create_react_agent(
        llm,
        tools=tools_listado
    )


    # ==================================================
    # 5. NODOS DE LOS AGENTES
    # ==================================================

    async def nodo_recepcion(state: AgentState):

        instrucciones = SystemMessage(content="""
        Eres un agente encargado de recibir documentos.

        Puedes copiar archivos desde la carpeta descargas
        a recepción o crear archivos nuevos con texto
        proporcionado por el usuario.

        Utiliza las herramientas MCP disponibles.

        Si el usuario quiere copiar un archivo, utiliza
        copiar_archivo.

        Si el usuario quiere guardar un texto, utiliza
        crear_archivo.

        No inventes nombres de archivos ni afirmes que
        una operación se ha realizado si la herramienta
        no confirma que ha terminado correctamente.

        Responde al usuario explicando el resultado.
        """)

        respuesta = await agente_recepcion.ainvoke({
            "messages": [
                instrucciones,
                ultimo_mensaje_usuario(state)
            ]
        })

        # Añadir únicamente la respuesta final al estado.
        return {
            "messages": [respuesta["messages"][-1]]
        }


    async def nodo_clasificador(state: AgentState):

        instrucciones = SystemMessage(content=f"""
        Eres un agente encargado de clasificar documentos.

        Tu objetivo es organizar todos los archivos pendientes
        que se encuentren en la carpeta recepción.

        Sigue estos pasos:

        1. Utiliza listar_archivos_recepcion para obtener
           los documentos pendientes.

        2. Lee cada documento utilizando leer_archivo.

        3. Analiza su contenido y decide qué tema le corresponde.

        4. Solo puedes seleccionar una de estas categorías:
           {", ".join(TEMAS)}

        5. Utiliza mover_archivo para trasladar cada documento
           a su categoría correspondiente.

        Si el contenido no encaja claramente en ningún tema,
        utiliza la categoría otros.

        No inventes categorías ni nombres de archivos.

        No afirmes que un archivo se ha clasificado si la
        herramienta MCP no confirma el movimiento.

        Al terminar, informa de los documentos organizados
        y de los posibles errores.
        """)

        respuesta = await agente_clasificador.ainvoke({
            "messages": [
                instrucciones,
                ultimo_mensaje_usuario(state)
            ]
        })

        return {
            "messages": [respuesta["messages"][-1]]
        }


    async def nodo_listado(state: AgentState):

        instrucciones = SystemMessage(content=f"""
        Eres un agente encargado de consultar documentos.

        Puedes realizar dos tipos de consultas:

        1. Si el usuario quiere consultar los documentos
        pendientes de clasificación en recepción,
        utiliza listar_archivos_recepcion.

        2. Si el usuario quiere consultar los documentos
        de una categoría temática, utiliza
        listar_archivos_tema.

        Las categorías disponibles son:
        {", ".join(TEMAS)}

        No inventes archivos ni resultados.

        Utiliza siempre la herramienta correspondiente
        a la consulta del usuario.

        Devuelve al usuario el listado obtenido.
        """)

        respuesta = await agente_listado.ainvoke({
            "messages": [
                instrucciones,
                ultimo_mensaje_usuario(state)
            ]
        })

        return {
            "messages": [respuesta["messages"][-1]]
        }


    # ==================================================
    # 6. CONSTRUCCIÓN DEL GRAFO
    # ==================================================

    grafo = StateGraph(AgentState)

    # Registrar los nodos.
    grafo.add_node("enrutador", nodo_enrutador)
    grafo.add_node("recepcion", nodo_recepcion)
    grafo.add_node("clasificador", nodo_clasificador)
    grafo.add_node("listado", nodo_listado)

    # Definir el inicio.
    grafo.add_edge(START, "enrutador")

    # Decidir qué agente se ejecutará.
    grafo.add_conditional_edges(
        "enrutador",
        leer_decision,
        {
            "recepcion": "recepcion",
            "clasificador": "clasificador",
            "listado": "listado"
        }
    )

    # Todos los agentes terminan el recorrido.
    grafo.add_edge("recepcion", END)
    grafo.add_edge("clasificador", END)
    grafo.add_edge("listado", END)

    return grafo.compile()


# ==================================================
# 7. INTERACCIÓN CON EL USUARIO
# ==================================================

async def main():

    # Crear y compilar el grafo.
    app = await crear_grafo()

    # Historial de conversación.
    historial = []

    print("\n====================================")
    print("     GESTOR DE DOCUMENTOS")
    print("====================================")
    print("Escribe 'salir' para terminar.\n")

    while True:

        pregunta = input("Usuario: ").strip()

        if pregunta.lower() == "salir":
            print("Finalizando el programa.")
            break

        if not pregunta:
            continue

        # Añadir la petición al historial.
        historial.append(HumanMessage(content=pregunta))

        # Ejecutar el grafo.
        resultado = await app.ainvoke({
            "messages": historial,
            "next_agent": ""
        })

        # Actualizar el historial.
        historial = resultado["messages"]

        # Mostrar la respuesta final.
        respuesta = historial[-1]

        print("\nAsistente:", obtener_texto_mensaje(respuesta))
        print()


if __name__ == "__main__":
    asyncio.run(main())
