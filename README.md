# Clasificador de documentos con LangGraph y MCP

Asistente de terminal que gestiona archivos de texto mediante lenguaje natural.
Un **grafo LangGraph** decide qué agente atiende cada petición, y los agentes
trabajan sobre el disco a través de las herramientas que expone un
**servidor MCP**. El LLM puede ser **Gemini** (nube) u **Ollama** (local).

## Cómo funciona

```
Usuario ──► enrutador (LLM) ──┬──► recepcion     ──► fin
                              ├──► clasificador  ──► fin
                              └──► listado       ──► fin
                                        │
                                        ▼
                         Servidor MCP (http://127.0.0.1:8000/mcp)
                                        │
                                        ▼
                                  documentos/
```

1. **Enrutador**: el LLM lee la petición y elige uno de los tres agentes.
2. **Agentes**:

   | Agente         | Qué hace                                                        | Herramientas MCP                                   |
   |----------------|-----------------------------------------------------------------|----------------------------------------------------|
   | `recepcion`    | Copia un archivo de `descargas` o guarda un texto como archivo. | `copiar_archivo`, `crear_archivo`                  |
   | `clasificador` | Clasifica todos los archivos de `recepcion` y los mueve a su tema. | `listar_archivos_recepcion`, `leer_archivo`, `mover_archivo` |
   | `listado`      | Lista los archivos de un tema o los pendientes en `recepcion`.  | `listar_archivos_tema`, `listar_archivos_recepcion` |

   `recepcion` y `listado` son agentes ReAct (el LLM decide qué herramienta
   usar). El `clasificador` recorre los archivos desde el código y solo pide
   al LLM el tema de cada uno, para evitar que modelos pequeños se inventen
   nombres de archivo.

3. **Temas disponibles** (definidos en [config.py](config.py)):
   `programacion`, `inteligencia_artificial`, `bases_de_datos`, `deportes`,
   `finanzas`, `otros`. Si un texto no encaja en ninguno, va a `otros`.

## Estructura del proyecto

```
├── config.py          # Lista de temas y conexión con el LLM (Gemini u Ollama)
├── servidor_mcp.py    # Servidor MCP con las herramientas de archivos
├── grafo_agentes.py   # Grafo LangGraph: enrutador + 3 agentes + bucle de chat
├── requirements.txt
├── .env.example       # Plantilla de configuración
└── documentos/
    ├── descargas/     # Archivos de origen (incluye 3 ejemplos)
    ├── recepcion/     # Archivos pendientes de clasificar
    └── temas/<tema>/  # Archivos ya clasificados
```

Las carpetas de `documentos/` se crean solas al arrancar el servidor.
`recepcion/` y `temas/` están en `.gitignore`.

## Instalación

Requiere Python 3.10 o superior.

**PowerShell**

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

**Bash (Git Bash en Windows)**

```bash
python -m venv .venv
source .venv/Scripts/activate
pip install -r requirements.txt
```

> En Linux o macOS la activación es `source .venv/bin/activate`.

> `mcp<2` es intencionado: `langchain-mcp-adapters` necesita la API 1.x de MCP.

## Configuración

Copia `.env.example` como `.env` y elige el proveedor. El `.env` no se sube al
repositorio porque contiene la clave API.

**Gemini**

```env
GEMINI_API_KEY=tu_clave
PROVEEDOR_LLM=gemini
MODELO_LLM=gemini-3.5-flash-lite
```

**Ollama (local)** — instala Ollama y ejecuta `ollama pull llama3.1`:

```env
PROVEEDOR_LLM=ollama
MODELO_LLM=llama3.1
```

Si no se define nada, se usa Ollama con `llama3.1` por defecto.

## Ejecución

Necesitas **dos terminales** en la carpeta del proyecto, cada una con el
entorno virtual activado (`.\.venv\Scripts\Activate.ps1` en PowerShell o
`source .venv/Scripts/activate` en Bash).

1. Arranca el servidor MCP y déjalo abierto:

   ```
   python servidor_mcp.py
   ```

2. Arranca el asistente:

   ```
   python grafo_agentes.py
   ```

Escribe tus peticiones tras `Usuario:` y `salir` para terminar. En pantalla
verás el agente elegido (`[enrutador -> ...]`) y la respuesta de cada
herramienta (`[tool ...]`).

## Ejemplo de uso

Usando los archivos de ejemplo de `documentos/descargas/`:

| Petición                                                     | Agente         |
|--------------------------------------------------------------|----------------|
| `Copia deportes.txt desde descargas a recepción`             | `recepcion`    |
| `Copia finanzas.txt desde descargas a recepción`             | `recepcion`    |
| `Guarda un archivo llamado ia con el texto redes neuronales` | `recepcion`    |
| `Lista los archivos de recepción`                            | `listado`      |
| `Clasifica todos los documentos pendientes`                  | `clasificador` |
| `Lista los archivos del tema deportes`                       | `listado`      |
| `Lista los archivos del tema inteligencia_artificial`        | `listado`      |

### Dónde acaba cada archivo

El clasificador mueve cada archivo de `recepcion` a
`documentos/temas/<tema>/`, donde `<tema>` es uno de los seis temas fijos:

| Tema                      | Carpeta de destino                           |
|---------------------------|----------------------------------------------|
| `programacion`            | `documentos/temas/programacion/`             |
| `inteligencia_artificial` | `documentos/temas/inteligencia_artificial/`  |
| `bases_de_datos`          | `documentos/temas/bases_de_datos/`           |
| `deportes`                | `documentos/temas/deportes/`                 |
| `finanzas`                | `documentos/temas/finanzas/`                 |
| `otros`                   | `documentos/temas/otros/`                    |

- La carpeta de un tema solo se crea cuando se mueve a ella el primer archivo.
- Va a `otros` el texto que no trata claramente de ningún tema, y también
  cuando la respuesta del LLM no coincide con ningún tema de la lista.
- El tema lo decide el LLM leyendo el contenido, no el nombre del archivo,
  así que el resultado puede variar según el modelo.

Con el ejemplo anterior, lo esperado es:

| Archivo         | Contenido                   | Tema esperado             |
|-----------------|-----------------------------|---------------------------|
| `deportes.txt`  | Fútbol baloncesto deporte   | `deportes`                |
| `finanzas.txt`  | Inversiones ahorro economía | `finanzas`                |
| `ia.txt`        | redes neuronales            | `inteligencia_artificial` |

Si además copias `programacion.txt`, debería acabar en `programacion`.

## Herramientas del servidor MCP

| Herramienta                 | Descripción                                               |
|-----------------------------|-----------------------------------------------------------|
| `copiar_archivo`            | Copia un `.txt` de `descargas` a `recepcion`.             |
| `crear_archivo`             | Crea un `.txt` en `recepcion` con el texto indicado.      |
| `listar_archivos_recepcion` | Lista los `.txt` pendientes en `recepcion`.               |
| `leer_archivo`              | Devuelve el contenido de un archivo de `recepcion`.       |
| `mover_archivo`             | Mueve un archivo de `recepcion` a `temas/<tema>`.         |
| `listar_archivos_tema`      | Lista los archivos de un tema.                            |

Todas añaden `.txt` al nombre si falta y descartan rutas, de modo que solo
pueden actuar dentro de `documentos/`.
