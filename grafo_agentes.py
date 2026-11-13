"""Grafo de agentes LangGraph que usa las tools del servidor MCP.

Flujo:  usuario -> enrutador -> (recepcion | clasificador | listado) -> fin
"""

import asyncio
import os
from typing import Annotated, TypedDict

from langchain_core.messages import AIMessage, HumanMessage
from langchain_mcp_adapters.client import MultiServerMCPClient
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages
from langgraph.prebuilt import create_react_agent

from config import TEMAS, obtener_llm

# Cambiar de modelo = cambiar PROVEEDOR_LLM y MODELO_LLM en el .env
llm = obtener_llm(
    os.getenv("PROVEEDOR_LLM", "ollama"), os.getenv("MODELO_LLM", "llama3.1")
)

AGENTES = ["recepcion", "clasificador", "listado"]


class Estado(TypedDict):
    messages: Annotated[list, add_messages]
    siguiente: str


def texto(mensaje) -> str:
    """Gemini a veces devuelve el contenido como lista de bloques: lo une en texto."""
    if isinstance(mensaje.content, list):
        return "".join(
            b.get("text", "") if isinstance(b, dict) else str(b)
            for b in mensaje.content
        )
    return mensaje.content


def enrutador(state: Estado):
    """El LLM decide qué agente atiende la petición."""
    peticion = state["messages"][-1].content
    respuesta = texto(
        llm.invoke(
            "Elige el agente para esta petición y responde SOLO con su nombre:\n"
            "- recepcion: copiar un archivo desde descargas o guardar un texto como archivo\n"
            "- clasificador: clasificar/organizar los archivos de recepcion por temas\n"
            "- listado: listar los archivos de un tema o de recepcion\n"
            f"Petición: {peticion}"
        )
    ).lower()
    # Se elige el agente que el LLM nombra PRIMERO (no el primero de la lista)
    destino = min(
        (a for a in AGENTES if a in respuesta), key=respuesta.find, default="recepcion"
    )
    print(f"[enrutador -> {destino}]")
    return {"siguiente": destino}


async def crear_grafo():
    # 1. Conexión con el servidor MCP
    cliente = MultiServerMCPClient(
        {"gestor": {"transport": "streamable_http", "url": "http://127.0.0.1:8000/mcp"}}
    )
    tools = {t.name: t for t in await cliente.get_tools()}
    print(f"\nHerramientas MCP disponibles ({len(tools)}):")
    for t in tools.values():
        descripcion = (t.description or "").strip().split("\n")[0]
        print(f"  • {t.name:<27} {descripcion}")

    # 2. Un agente por funcionalidad, cada uno con sus tools
    recepcion = create_react_agent(
        llm,
        [tools["copiar_archivo"], tools["crear_archivo"]],
        prompt="Copia archivos de descargas a recepcion con copiar_archivo, o guarda "
        "el texto del usuario con crear_archivo. Responde con el resultado.",
    )

    async def usar_tool(nombre: str, **args) -> str:
        """Llama a una tool del servidor MCP y devuelve su respuesta como texto."""
        resultado = await tools[nombre].ainvoke(args)
        if isinstance(resultado, list):  # lista de bloques de contenido MCP
            resultado = "".join(
                b.get("text", "") if isinstance(b, dict) else str(b) for b in resultado
            )
        respuesta = str(resultado)
        print(f"  [tool {nombre}] {respuesta}")
        return respuesta

    async def clasificador(state: Estado):
        """Recorre los archivos de recepcion; el LLM solo decide el tema de cada uno.

        El recorrido (listar -> leer -> mover) lo hace el código, no el LLM, porque los
        modelos pequeños se inventan nombres de archivo al encadenar varias tools.
        """
        listado_txt = await usar_tool("listar_archivos_recepcion")
        archivos = [a for a in listado_txt.splitlines() if a.endswith(".txt")]
        if not archivos:
            return {"messages": [AIMessage("No hay archivos en recepcion para clasificar.")]}

        resumen = []
        for archivo in archivos:
            contenido = await usar_tool("leer_archivo", nombre_archivo=archivo)
            respuesta = texto(await llm.ainvoke(
                f"Clasifica este texto en UNO de estos temas: {', '.join(TEMAS)}.\n"
                "Si el texto no trata claramente de ninguno de ellos, responde 'otros'.\n"
                "Responde SOLO con el nombre del tema, tal cual aparece en la lista.\n"
                f"Texto:\n{contenido[:3000]}"
            )).lower().replace(" ", "_")
            # Tema que el LLM nombra primero; si no reconoce ninguno -> 'otros'
            tema = min((t for t in TEMAS if t in respuesta), key=respuesta.find, default="otros")
            resumen.append(await usar_tool("mover_archivo", nombre_archivo=archivo, tema=tema))

        return {"messages": [AIMessage("Clasificación terminada:\n" + "\n".join(resumen))]}

    listado = create_react_agent(
        llm,
        [tools["listar_archivos_tema"], tools["listar_archivos_recepcion"]],
        prompt=f"Lista los archivos que pide el usuario. Temas válidos: {', '.join(TEMAS)}.",
    )

    # 3. Grafo: enrutador + 3 agentes
    grafo = StateGraph(Estado)
    grafo.add_node("enrutador", enrutador)
    grafo.add_node("recepcion", recepcion)
    grafo.add_node("clasificador", clasificador)
    grafo.add_node("listado", listado)

    grafo.add_edge(START, "enrutador")
    grafo.add_conditional_edges("enrutador", lambda e: e["siguiente"])
    for agente in AGENTES:
        grafo.add_edge(agente, END)
    return grafo.compile()


async def main():
    app = await crear_grafo()
    print("\nGESTOR DE DOCUMENTOS  (escribe 'salir' para terminar)\n")
    while (pregunta := input("Usuario: ").strip()).lower() != "salir":
        if pregunta:
            resultado = await app.ainvoke(
                {"messages": [HumanMessage(pregunta)], "siguiente": ""}
            )
            # Muestra lo que respondieron realmente las tools
            for m in resultado["messages"]:
                if m.type == "tool":
                    print(f"  [tool {m.name}] {texto(m)}")
            print("Asistente:", texto(resultado["messages"][-1]), "\n")


if __name__ == "__main__":
    asyncio.run(main())
