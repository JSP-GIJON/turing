"""
search_rules.py
---------------
Tool de búsqueda semántica sobre el reglamento de Magic indexado en ChromaDB.

Devuelve chunks estructurados con rule_id, section, text y score de similitud.
El agente NUNCA debe inventar números de regla: solo puede citar los que
devuelva esta función.
"""

from pathlib import Path
from typing import Optional

import chromadb
from chromadb.utils import embedding_functions
from dotenv import load_dotenv

load_dotenv()

VECTOR_STORE_PATH = Path(__file__).parent.parent / "vector_store"
COLLECTION_NAME = "magic_rules"
EMBEDDING_MODEL = "paraphrase-multilingual-MiniLM-L12-v2"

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

    # Ordenar de mayor a menor similitud
    output.sort(key=lambda x: x["score"], reverse=True)
    return output
