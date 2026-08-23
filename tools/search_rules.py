"""
search_rules.py
---------------
Tool de búsqueda semántica sobre el reglamento de Magic indexado en ChromaDB.

Devuelve chunks estructurados con rule_id, section, text y score de similitud.
El agente NUNCA debe inventar números de regla: solo puede citar los que
devuelva esta función.
"""

import time
from pathlib import Path
from typing import Optional

import chromadb
from chromadb.utils import embedding_functions
from dotenv import load_dotenv

from logging_utils import bind_trace_id, clear_trace_id, setup_logging

logger = setup_logging(name="mtg_helper.tools.search_rules")
load_dotenv()

VECTOR_STORE_PATH = Path(__file__).parent.parent / "vector_store"
COLLECTION_NAME = "magic_rules"
EMBEDDING_MODEL = "all-MiniLM-L6-v2"

_client: Optional[chromadb.PersistentClient] = None
_collection = None


def _get_collection():
    global _client, _collection
    if _collection is not None:
        return _collection

    _client = chromadb.PersistentClient(path=str(VECTOR_STORE_PATH))

    ef = embedding_functions.SentenceTransformerEmbeddingFunction(
        model_name=EMBEDDING_MODEL,
    )
    _collection = _client.get_collection(name=COLLECTION_NAME, embedding_function=ef)
    return _collection


def search_rules(query: str, n_results: int = 5) -> list[dict]:
    """
    Busca reglas relevantes para la consulta dada.

    Args:
        query: Pregunta o descripción en lenguaje natural.
        n_results: Número máximo de reglas a devolver (default: 5).

    Returns:
        Lista de dicts con:
            - rule_id  (str): identificador oficial, ej. "510.4"
            - section  (str): sección del reglamento, ej. "Turn Structure"
            - text     (str): texto completo de la regla
            - score    (float): similitud coseno [0, 1], mayor = más relevante
            - source   (str): "Magic Comprehensive Rules 2026-04-17"
    """
    trace_id, token = bind_trace_id()
    start = time.perf_counter()
    logger.info(
        "rules_search_started",
        extra={
            "event": "rules_search_started",
            "component": "search_rules",
            "query": query,
            "n_results": n_results,
            "trace_id": trace_id,
        },
    )
    try:
        collection = _get_collection()

        results = collection.query(
            query_texts=[query],
            n_results=n_results,
            include=["documents", "metadatas", "distances"],
        )

        output = []
        for doc, meta, dist in zip(
            results["documents"][0],
            results["metadatas"][0],
            results["distances"][0],
        ):
            # ChromaDB devuelve distancia coseno [0,2]; convertimos a similitud [0,1]
            score = round(1 - dist / 2, 4)
            output.append(
                {
                    "rule_id": meta["rule_id"],
                    "section": meta["section"],
                    "text": doc,
                    "score": score,
                    "source": meta["source"],
                }
            )

        output.sort(key=lambda x: x["score"], reverse=True)
        logger.info(
            "rules_search_completed",
            extra={
                "event": "rules_search_completed",
                "component": "search_rules",
                "query": query,
                "trace_id": trace_id,
                "hit_count": len(output),
                "rule_ids": [item["rule_id"] for item in output[:5]],
                "latency_ms": round((time.perf_counter() - start) * 1000, 2),
                "status": "success",
            },
        )
        return output
    except Exception as exc:
        logger.exception(
            "rules_search_error",
            extra={
                "event": "rules_search_error",
                "component": "search_rules",
                "query": query,
                "trace_id": trace_id,
                "error": str(exc),
                "status": "error",
            },
        )
        raise
    finally:
        clear_trace_id(token)
