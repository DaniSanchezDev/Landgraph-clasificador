"""Grafo de agentes LangGraph que usa las tools del servidor MCP.

Flujo:  usuario -> enrutador -> (recepcion | clasificador | listado) -> fin
"""

import asyncio
import os
from typing import Annotated, TypedDict

from langchain_core.messages import HumanMessage
from langchain_mcp_adapters.client import MultiServerMCPClient
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages
from langgraph.prebuilt import create_react_agent

from config import TEMAS, obtener_llm

# Cambiar de modelo = cambiar PROVEEDOR_LLM y MODELO_LLM en el .env
llm = obtener_llm(os.getenv("PROVEEDOR_LLM", "ollama"), os.getenv("MODELO_LLM", "llama3.1"))

AGENTES = ["recepcion", "clasificador", "listado"]


class Estado(TypedDict):
    messages: Annotated[list, add_messages]
    siguiente: str


def texto(mensaje) -> str:
    """Gemini a veces devuelve el contenido como lista de bloques: lo une en texto."""
    if isinstance(mensaje.content, list):
        return "".join(b.get("text", "") if isinstance(b, dict) else str(b) for b in mensaje.content)
    return mensaje.content


def enrutador(state: Estado):
    """El LLM decide qué agente atiende la petición."""
    peticion = state["messages"][-1].content
    respuesta = texto(llm.invoke(
        "Elige el agente para esta petición y responde SOLO con su nombre:\n"
        "- recepcion: copiar un archivo desde descargas o guardar un texto como archivo\n"
        "- clasificador: clasificar/organizar los archivos de recepcion por temas\n"
        "- listado: listar los archivos de un tema o de recepcion\n"
        f"Petición: {peticion}"
    )).lower()
    destino = next((a for a in AGENTES if a in respuesta), "recepcion")
    print(f"[enrutador -> {destino}]")
    return {"siguiente": destino}


async def crear_grafo():
    # 1. Conexión con el servidor MCP (debe estar arrancado) y carga de sus tools
    cliente = MultiServerMCPClient({
        "gestor": {"transport": "streamable_http", "url": "http://127.0.0.1:8000/mcp"}
    })
    tools = {t.name: t for t in await cliente.get_tools()}
    print("Tools MCP cargadas:", ", ".join(tools))

    # 2. Un agente ReAct por funcionalidad, cada uno con sus tools
    recepcion = create_react_agent(
        llm, [tools["copiar_archivo"], tools["crear_archivo"]],
        prompt="Copia archivos de descargas a recepcion con copiar_archivo, o guarda "
               "el texto del usuario con crear_archivo. Responde con el resultado.")

    clasificador = create_react_agent(
        llm, [tools["listar_archivos_recepcion"], tools["leer_archivo"], tools["mover_archivo"]],
        prompt="Lista los archivos de recepcion, lee cada uno y, según su contenido, "
               f"muévelo con mover_archivo a uno de estos temas: {', '.join(TEMAS)}. "
               "Si no encaja en ninguno usa 'otros'. Al final resume qué has movido.")

    listado = create_react_agent(
        llm, [tools["listar_archivos_tema"], tools["listar_archivos_recepcion"]],
        prompt=f"Lista los archivos que pide el usuario. Temas válidos: {', '.join(TEMAS)}.")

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
            resultado = await app.ainvoke({"messages": [HumanMessage(pregunta)], "siguiente": ""})
            print("Asistente:", texto(resultado["messages"][-1]), "\n")


if __name__ == "__main__":
    asyncio.run(main())
