# Gestor de documentos con LangGraph y MCP

Este proyecto implementa los requisitos del enunciado:

- `servidor_mcp.py` expone las herramientas MCP para copiar, crear, leer,
  mover y listar archivos de texto.
- `grafo_agentes.py` construye un grafo LangGraph con un enrutador y tres
  agentes: recepción, clasificación y listado.
- `config.py` centraliza la conexión al LLM y permite alternar Gemini y Ollama.

## Preparación

Con el entorno virtual activado, instala las dependencias:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

`mcp<2` es intencionado: la versión instalada de `langchain-mcp-adapters`
requiere la API 1.x de MCP.

Copia `.env.example` como `.env` y completa la clave de Gemini. El `.env`
actual no se sube al repositorio porque contiene secretos.

Para usar Gemini basta con:

```env
GEMINI_API_KEY=tu_clave
PROVEEDOR_LLM=gemini
MODELO_LLM=gemini-3.5-flash-lite
```

Para probar con Ollama local, instala Ollama, ejecuta `ollama pull llama3.1`
y cambia solamente estas dos variables:

```env
PROVEEDOR_LLM=ollama
MODELO_LLM=llama3.1
```

## Ejecución

Abre dos terminales en esta carpeta. En la primera inicia el servicio MCP:

```powershell
.\.venv\Scripts\python.exe servidor_mcp.py
```

Mantén esa terminal abierta. En la segunda inicia el grafo:

```powershell
.\.venv\Scripts\python.exe grafo_agentes.py
```

El servidor crea automáticamente `documentos/descargas`,
`documentos/recepcion` y `documentos/temas`.

## Secuencia de prueba para las capturas

1. Crea manualmente `documentos/descargas/deporte.txt` con el contenido
   breve `partido de fútbol`.
2. En el agente escribe: `Copia deporte.txt desde descargas a recepción`.
3. Escribe: `Guarda un archivo llamado ia con el texto redes neuronales`.
4. Escribe: `Clasifica todos los documentos pendientes`.
5. Escribe: `Lista los archivos del tema deportes`.
6. Escribe: `Lista los archivos del tema inteligencia_artificial`.
7. Escribe `salir`.

Para el PDF, captura la terminal del servidor mostrando que está escuchando y
la terminal del agente mostrando los pasos 2 a 6, incluida la línea
`Agente seleccionado` y las respuestas de las herramientas. No incluyas la
clave API en ninguna captura.
