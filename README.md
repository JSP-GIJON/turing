# Turing

Proyecto de ayuda para consultas sobre Magic: The Gathering centrado en dos capacidades principales:

- búsqueda semántica de reglas del reglamento
- búsqueda y filtrado de cartas con validación local y soporte MCP/agent

La idea es ofrecer un asistente útil para preguntas como “¿qué pasa con el combate en el paso de combate?”, “¿qué cartas rojas tienen flying y coste 3?” o “muéstrame detalles de un artefacto legendario concreto”.

## ¿Qué hace este proyecto?

Este repositorio combina:

- un motor de búsqueda vectorial sobre reglas del reglamento de MTG
- búsquedas de cartas usando la MTG API
- un servicio FastAPI para exponer endpoints HTTP
- un servidor MCP para que agentes y Copilot puedan invocar tools
- trazabilidad estructurada en JSON para depurar ejecuciones

## Arquitectura general

- [main.py](main.py): API FastAPI con endpoints para reglas y cartas
- [mcp_server.py](mcp_server.py): servidor MCP con herramientas expuestas a agentes
- [tools/search_rules.py](tools/search_rules.py): recuperación semántica de reglas
- [tools/search_cards.py](tools/search_cards.py): búsquedas y filtros de cartas
- [logging_utils.py](logging_utils.py): trazabilidad y logging JSON
- [vector_store/](vector_store/): almacenamiento vectorial de chunks de reglas
- [data/](data/): material auxiliar y datos del proyecto
- [docs/](docs/): documentación de APIs y referencias técnicas

## Funcionalidades principales

### 1. Búsqueda de reglas

Permite hacer consultas en lenguaje natural sobre reglas del reglamento de MTG y recuperar fragmentos relevantes con puntuación y metadata.

Ejemplos:

- “phases of a turn”
- “combat damage rules”
- “what happens when a creature blocks”

### 2. Búsqueda de cartas

Se apoyan filtros como:

- nombre
- colores
- tipos y subtipos
- set
- rareza
- formato y legalidad
- coste convertido (CMC)
- texto o palabras clave

Incluye validación local para evitar errores en combinaciones de filtros no compatibles.

### 3. Detalle de carta

Se puede consultar información detallada de una carta por nombre o por multiverse_id.

### 4. Trazabilidad JSON

Cada ejecución registra eventos relevantes con un trace_id común para correlacionar la cadena completa de llamadas. Esto ayuda a diagnosticar si un fallo está en routing, retrieval, filtros, llamadas a API o respuesta final.

Los logs se escriben en [logs/mtg_helper.jsonl](logs/mtg_helper.jsonl) y su destino se puede cambiar con la variable de entorno `MTG_JSON_LOG_PATH`.

## Requisitos

- Python 3.11+
- entorno virtual .venv
- dependencias de [requirements.txt](requirements.txt)

## Instalación

Desde la raíz del proyecto:

```bash
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Si necesitas variables de entorno, crea un archivo `.env` con los valores requeridos por tu configuración local.

## Ejecución de la API

Inicia la API con FastAPI/Uvicorn:

```bash
.\.venv\Scripts\python.exe -m uvicorn main:app --reload
```

Tras arrancar, puedes abrir:

- http://localhost:8000/docs
- http://localhost:8000/health

## Endpoints disponibles

### Health check

```http
GET /health
```

### Búsqueda de reglas

```http
GET /rules/search?q=phases of a turn&n_results=5
```

### Búsqueda de cartas

```http
GET /cards/search?name=ancestor%20sages&colors=W&game_format=Commander
```

### Detalle de carta

```http
GET /cards/detail?name=Ancestor%20Sages
```

## Servidor MCP para Copilot / agentes

El proyecto expone tools para agentes a través de [mcp_server.py](mcp_server.py):

- `mtg_search_rules`
- `mtg_search_cards`
- `mtg_get_card_details`

Esto permite integrar el proyecto con Copilot Chat o agentes que usen MCP en VS Code.

## Uso en VS Code / Copilot

Para que funcione correctamente:

1. Abre la carpeta raíz del proyecto en VS Code.
2. Asegúrate de que GitHub Copilot esté activo.
3. Verifica que el entorno virtual exista y que las dependencias estén instaladas.
4. Si VS Code solicita confiar en el workspace, acepta.
5. Si el MCP server no carga automáticamente, revisa la configuración del proyecto y reinicia la ventana.

## Validación rápida

Ejecuta la suite de pruebas:

```bash
.\.venv\Scripts\python.exe -m pytest -q
```

## Trazabilidad y depuración

La trazabilidad se centraliza en [logging_utils.py](logging_utils.py) y se emite en formato JSON para cada evento relevante.

Campos típicos:

- timestamp
- level
- logger
- message
- trace_id
- event
- component
- query
- n_results
- hit_count
- rule_ids
- latency_ms
- status
- error

Se guarda en [logs/mtg_helper.jsonl](logs/mtg_helper.jsonl). Para depurar una consulta concreta, sigue el mismo `trace_id` a través de todos los eventos.

## Estructura del repositorio

```text
.
├── main.py
├── mcp_server.py
├── logging_utils.py
├── requirements.txt
├── README.md
├── conftest.py
├── tools/
│   ├── search_cards.py
│   └── search_rules.py
├── data/
├── docs/
├── ingestion/
├── logs/
├── tests/
├── vector_store/
└── APARTADO 2/
```

## Documentación relacionada

- [docs/api/mtg_api_agent_reference.md](docs/api/mtg_api_agent_reference.md)
- [APARTADO 2/enunciado.md](APARTADO%202/enunciado.md)
- [APARTADO 2/code_review.md](APARTADO%202/code_review.md)

## Notas

Este repositorio está pensado como proyecto de demostración y desarrollo de un agente de MTG con retrieval, filtros y herramientas MCP. Puede ampliarse con más fuentes de datos, mejor prompt engineering o una capa de agente más completo con memoria y orquestación.
