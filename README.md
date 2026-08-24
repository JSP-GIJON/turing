# turing

## Trazabilidad y logging JSON

Este proyecto incluye trazabilidad estructurada para monitorizar el flujo de ejecución de la app y del buscador de reglas. La idea es poder seguir una consulta desde el punto de entrada hasta el resultado final, con un `trace_id` común por cada ejecución.

### Qué se registra

Los logs salen en formato JSON, con campos como:

- `timestamp`
- `level`
- `logger`
- `message`
- `trace_id`
- `event`
- `component`
- `query`
- `route`
- `n_results`
- `hit_count`
- `rule_ids`
- `latency_ms`
- `status`
- `error`

Esto permite distinguir fácilmente si el problema está en:

- routing
- búsqueda de reglas
- recuperación de chunks
- generación de respuesta
- errores de ejecución

Además, cada evento se persiste en `logs/mtg_helper.jsonl` (un JSON por línea) para poder consultarlo después.
Puedes cambiar la ruta con la variable de entorno `MTG_JSON_LOG_PATH`.

### Flujo trazado

El sistema registra eventos clave en estas etapas:

1. `request_received` / `health_check`
2. `route_decision`
3. `rules_search_started`
4. `rules_search_completed`
5. `rules_search_error`
6. `cards_search_*` si aplica
7. `card_detail_*` si aplica

### Ejemplo de salida

```json
{
  "timestamp": "2026-08-23T11:37:46.649488Z",
  "level": "INFO",
  "logger": "mtg_helper.tools.search_rules",
  "message": "rules_search_started",
  "trace_id": "899c7cb3fda9",
  "event": "rules_search_started",
  "component": "search_rules",
  "query": "phases of a turn",
  "n_results": 2
}
```

```json
{
  "timestamp": "2026-08-23T11:38:08.022280Z",
  "level": "INFO",
  "logger": "mtg_helper.tools.search_rules",
  "message": "rules_search_completed",
  "trace_id": "899c7cb3fda9",
  "event": "rules_search_completed",
  "component": "search_rules",
  "query": "phases of a turn",
  "rule_ids": ["505.1a", "500.10a"],
  "hit_count": 2,
  "latency_ms": 21372.71,
  "status": "success"
}
```

### Implementación

La trazabilidad está centralizada en:

- [logging_utils.py](logging_utils.py)
- [main.py](main.py)
- [tools/search_rules.py](tools/search_rules.py)

El formatter usa JSON y genera automáticamente un `trace_id` por ejecución. De esta forma puedes correlacionar eventos en una sola consulta y detectar si el fallo está en retrieval, routing o respuesta final.

### Uso recomendando para evaluación

Para depurar el sistema en evaluación, conviene revisar el trace completo de una consulta en este orden:

1. `route_decision`
2. `rules_search_started`
3. `rules_search_completed`
4. `rule_ids` recuperadas
5. respuesta final del agente

Si falta alguno de esos pasos, es un indicador muy claro de dónde está el fallo.

## Requisitos y ejecución

- Python 3.11+
- entorno virtual en `.venv`
- dependencias de [requirements.txt](requirements.txt)

### Validación rápida

```bash
.\.venv\Scripts\python.exe -m pytest -q
```

Esto permite comprobar que la trazabilidad y la búsqueda de reglas siguen funcionando correctamente.

## Referencia de API de cartas

La guía compacta para uso del agente sobre la MTG API está en:

- [docs/api/mtg_api_agent_reference.md](docs/api/mtg_api_agent_reference.md)

Incluye endpoints, filtros, paginación, límites, manejo de errores y recomendaciones de implementación para tools.

## Uso de agentes en Copilot (VS Code)

Este repositorio ya incluye agentes de Copilot en `.github/agents/`:

- `MTG Orchestrator`
- `Card Search Agent`
- `rules_interaction_agent`

Al abrir la carpeta en VS Code, Copilot suele detectarlos automáticamente. No hace falta instalarlos uno por uno.

### Lo que sí debes preparar

1. Tener GitHub Copilot activo en VS Code.
2. Abrir este workspace (no solo archivos sueltos).
3. Confiar en el workspace si VS Code lo solicita.
4. Tener el entorno virtual `.venv` creado e instalar dependencias:

```bash
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### MCP server (tools del agente)

La conexión de tools está definida en `.vscode/mcp.json` y usa:

- Python: `${workspaceFolder}\\.venv\\Scripts\\python.exe`
- Servidor: `${workspaceFolder}\\mcp_server.py`

Esto significa que los agentes podrán usar tools (`mtg_search_cards`, `mtg_search_rules`, `mtg_get_card_details`) cuando el MCP server esté permitido/iniciado por Copilot en VS Code.

Si Copilot pide confirmación para habilitar tools o arrancar el servidor MCP, acepta el prompt.

### Verificación rápida

1. Abre Copilot Chat en este workspace.
2. Invoca un agente (por ejemplo, `MTG Orchestrator`) o haz una consulta de reglas/cartas.
3. Comprueba que responde usando búsqueda de reglas/cartas (no solo texto genérico).
4. Si falla, revisa que existe `.venv` y que `requirements.txt` está instalado.

### Diagnóstico rápido si no aparecen agentes

- Verifica que existen los archivos en `.github/agents/*.agent.md`.
- Recarga la ventana de VS Code (`Developer: Reload Window`).
- Asegúrate de estar en la carpeta raíz del proyecto `turing`.