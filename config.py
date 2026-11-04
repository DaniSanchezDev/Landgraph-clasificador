"""Configuración de los modelos de lenguaje del proyecto."""

import os

from dotenv import load_dotenv


load_dotenv()


def obtener_llm(proveedor: str, modelo: str):
    """Devuelve el cliente LangChain del proveedor y modelo indicados."""
    proveedor = proveedor.lower().strip()

    if proveedor == "gemini":
        from langchain_google_genai import ChatGoogleGenerativeAI

        if not os.getenv("GEMINI_API_KEY"):
            raise RuntimeError(
                "Falta GEMINI_API_KEY. Añádela al archivo .env del proyecto."
            )

        return ChatGoogleGenerativeAI(model=modelo, temperature=0)

    if proveedor == "ollama":
        from langchain_ollama import ChatOllama

        return ChatOllama(model=modelo, temperature=0)

    raise ValueError(
        "Proveedor no válido. Usa 'gemini' u 'ollama'."
    )
