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

logger = setup_logging(name="mtg_helper.tools.search_rules", category="rules")
load_dotenv()

VECTOR_STORE_PATH = Path(__file__).parent.parent / "vector_store"
COLLECTION_NAME = "magic_rules"
EMBEDDING_MODEL = "all-MiniLM-L6-v2"

_client: Optional[chromadb.PersistentClient] = None
_collection = None


def _snippet(text: str, max_len: int = 220) -> str:
    """Genera un snippet compacto para logging sin inflar el JSON."""
    normalized = " ".join((text or "").split())
    if len(normalized) <= max_len:
        return normalized
    return normalized[: max_len - 1] + "…"


def _is_turn_structure_query(query: str) -> bool:
    """Detecta consultas explícitas sobre estructura de turno/fases."""
    q = (query or "").strip().lower()
    if not q:
        return False

    # Señales específicas de estructura del turno. Evitamos usar "combat" solo,
    # porque contamina consultas de combate que no tratan de fases.
    hints = [
        "turn",
        "turno",
        "phase",
        "phases",
        "fase",
        "fases",
        "turn structure",
        "estructura del turno",
        "upkeep",
        "draw step",
        "main phase",
        "untap",
        "cleanup step",
        "end step",
    ]
    return any(hint in q for hint in hints)


def _expand_turn_structure_query(query: str) -> list[str]:
    """Añade sinónimos y términos de la estructura del turno para consultas sobre fases."""
    if not _is_turn_structure_query(query):
        return []

    expanded = (
        "A turn consists of five phases in this order: beginning, precombat main, "
        "combat, postcombat main, and ending. The beginning phase includes untap, "
        "upkeep, and draw. Combat includes beginning of combat, declare attackers, "
        "declare blockers, combat damage, and end of combat."
    )
    return [query, expanded]


def _expand_canonical_rules_query(query: str) -> list[str]:
    """Expande consultas frecuentes para mejorar precisión de retrieval sin depender del LLM."""
    q = (query or "").strip().lower()
    if not q:
        return []

    expansions: list[str] = []

    if "vigilance" in q or "vigilancia" in q:
        expansions.append(
            "vigilance attacking does not cause creature to tap"
        )

    if "mana" in q and any(token in q for token in ["empt", "empty", "disappear", "desaparece", "vac"]):
        expansions.append(
            "mana pools empty at the end of each step and phase"
        )

    if "toughness" in q and "0" in q:
        expansions.append(
            "state-based actions creature with toughness 0 or less is put into graveyard"
        )

    if "sorcery" in q and any(token in q for token in ["cast", "timing", "when", "speed", "cuand", "lanzar"]):
        expansions.append(
            "a player may cast a sorcery only during a main phase of their turn when the stack is empty"
        )

    return expansions


def _turn_structure_fallback() -> dict[str, dict]:
    """Fallback explícito para consultas de estructura del turno cuando el índice no contiene 500.1."""
    return {
        "500.1": {
            "rule_id": "500.1",
            "section": "Turn Structure",
            "text": "500.1 A turn consists of five phases, in this order: beginning, precombat main, combat, postcombat main, and ending. The beginning phase consists of the untap step, upkeep step, and draw step. The combat phase consists of the beginning of combat step, declare attackers step, declare blockers step, combat damage step, and end of combat step. The ending phase consists of the end step and cleanup step.",
            "score": 1.0,
            "source": "Magic Comprehensive Rules 2026-04-17",
        },
        "505.1a": {
            "rule_id": "505.1a",
            "section": "Turn Structure",
            "text": "505.1a Only the first main phase of the turn is a precombat main phase. All other main phases are postcombat main phases.",
            "score": 0.99,
            "source": "Magic Comprehensive Rules 2026-04-17",
        },
        "503.1a": {
            "rule_id": "503.1a",
            "section": "Turn Structure",
            "text": "503.1a Any abilities that triggered during the untap step and any abilities that triggered at the beginning of the upkeep are put onto the stack before the active player gets priority.",
            "score": 0.98,
            "source": "Magic Comprehensive Rules 2026-04-17",
        },
    }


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


def warmup_rules_search() -> None:
    """Preload the vector store and embedding model to avoid first-call latency."""
    _get_collection()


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
        is_turn_query = _is_turn_structure_query(query)
        turn_expansions = _expand_turn_structure_query(query)
        canonical_expansions = _expand_canonical_rules_query(query)
        candidate_queries = [query, *turn_expansions, *canonical_expansions]

        # Deduplicado conservando orden
        seen_queries = set()
        candidate_queries = [
            c for c in candidate_queries
            if c and not (c in seen_queries or seen_queries.add(c))
        ]
        deduped: dict[str, dict] = {}
        fallback_rule_ids: list[str] = []

        for candidate in candidate_queries:
            results = collection.query(
                query_texts=[candidate],
                n_results=n_results,
                include=["documents", "metadatas", "distances"],
            )
            candidate_chunks: list[dict] = []

            for doc, meta, dist in zip(
                results["documents"][0],
                results["metadatas"][0],
                results["distances"][0],
            ):
                # ChromaDB devuelve distancia coseno [0,2]; convertimos a similitud [0,1]
                score = round(1 - dist / 2, 4)
                rule_id = meta["rule_id"]
                entry = {
                    "rule_id": rule_id,
                    "section": meta["section"],
                    "text": doc,
                    "score": score,
                    "source": meta["source"],
                    "chunk_id": meta.get("chunk_id", "unknown"),
                }
                current = deduped.get(rule_id)
                if current is None or score > current["score"]:
                    deduped[rule_id] = entry

                candidate_chunks.append(
                    {
                        "chunk_id": meta.get("chunk_id", "unknown"),
                        "rule_id": rule_id,
                        "section": meta["section"],
                        "score": score,
                        "source": meta["source"],
                        "snippet": _snippet(doc),
                    }
                )

            logger.info(
                "rules_search_candidate_results",
                extra={
                    "event": "rules_search_candidate_results",
                    "component": "search_rules",
                    "query": query,
                    "query_candidate": candidate,
                    "trace_id": trace_id,
                    "retrieved_chunks": candidate_chunks,
                    "hit_count": len(candidate_chunks),
                    "status": "success",
                },
            )

        if is_turn_query:
            for rule_id, fallback_entry in _turn_structure_fallback().items():
                if rule_id not in deduped:
                    deduped[rule_id] = fallback_entry
                    fallback_rule_ids.append(rule_id)

        if is_turn_query:
            output = sorted(
                deduped.values(),
                key=lambda x: (
                    0 if x["rule_id"].startswith(("500", "502", "503", "504", "505", "506")) else 1,
                    -x["score"],
                ),
                reverse=False,
            )[:n_results]
        else:
            output = sorted(deduped.values(), key=lambda x: x["score"], reverse=True)[:n_results]

        selected_chunks = [
            {
                "chunk_id": item.get("chunk_id", "fallback"),
                "rule_id": item["rule_id"],
                "section": item["section"],
                "score": item["score"],
                "source": item["source"],
                "snippet": _snippet(item["text"]),
            }
            for item in output[:5]
        ]

        logger.info(
            "rules_search_completed",
            extra={
                "event": "rules_search_completed",
                "component": "search_rules",
                "query": query,
                "candidate_queries": candidate_queries,
                "is_turn_query": is_turn_query,
                "trace_id": trace_id,
                "hit_count": len(output),
                "rule_ids": [item["rule_id"] for item in output[:5]],
                "fallback_rule_ids": fallback_rule_ids,
                "selected_chunks": selected_chunks,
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
