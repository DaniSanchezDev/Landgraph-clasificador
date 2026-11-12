"""Configuración común: conexión con el LLM y lista de temas."""

import os

from dotenv import load_dotenv

load_dotenv()  # Lee GEMINI_API_KEY, PROVEEDOR_LLM y MODELO_LLM del archivo .env

# Temas prefijados para clasificar (los usan el servidor MCP y los agentes).
TEMAS = ["programacion", "inteligencia_artificial", "bases_de_datos",
         "deportes", "finanzas", "otros"]


def obtener_llm(proveedor: str = "ollama", modelo: str = "llama3.1"):
    """Devuelve el objeto de conexión con el LLM elegido (ollama o gemini)."""
    if proveedor == "gemini":
        from langchain_google_genai import ChatGoogleGenerativeAI
        return ChatGoogleGenerativeAI(model=modelo, temperature=0,
                                      google_api_key=os.getenv("GEMINI_API_KEY"))
    if proveedor == "ollama":
        from langchain_ollama import ChatOllama
        return ChatOllama(model=modelo, temperature=0)
    raise ValueError("Proveedor no válido: usa 'gemini' u 'ollama'.")
