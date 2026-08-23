"""
ingest_rules.py
---------------
Parsea el PDF del reglamento de Magic, lo divide en chunks por número de regla,
genera embeddings y los almacena en ChromaDB local.

Uso:
    python ingestion/ingest_rules.py --pdf data/MagicComprehensiveRules.pdf

Solo necesita ejecutarse una vez (o cuando se actualice el reglamento).
El resultado se guarda en vector_store/ (gitignored).
"""

import argparse
import re
import sys
from pathlib import Path

import chromadb
from chromadb.utils import embedding_functions
from pypdf import PdfReader
from dotenv import load_dotenv

load_dotenv()

# ── Configuración ──────────────────────────────────────────────────────────────
VECTOR_STORE_PATH = Path(__file__).parent.parent / "vector_store"
COLLECTION_NAME = "magic_rules"
# Modelo ligero por defecto para acelerar demo/local setup.
# Se puede sobrescribir por CLI con --embedding-model.
DEFAULT_EMBEDDING_MODEL = "all-MiniLM-L6-v2"

# Detecta el inicio de una regla: 100. / 100.1 / 100.1a
RULE_PATTERN = re.compile(r"^(\d{3,}(?:\.\d+[a-z]?)?)\s+\S", re.MULTILINE)

# Secciones principales del reglamento (para metadata de categoría)
SECTION_MAP = {
    range(100, 200): "Game Concepts",
    range(200, 300): "Parts of a Card",
    range(300, 400): "Card Types",
    range(400, 500): "Zones",
    range(500, 600): "Turn Structure",
    range(600, 700): "Spells, Abilities and Effects",
    range(700, 800): "Additional Rules",
    range(800, 900): "Multiplayer Rules",
    range(900, 1000): "Casual Variants",
}


def get_section(rule_id: str) -> str:
    try:
        top = int(rule_id.split(".")[0])
        for r, name in SECTION_MAP.items():
            if top in r:
                return name
    except ValueError:
        pass
    return "Other"


def extract_text_from_pdf(pdf_path: Path) -> str:
    reader = PdfReader(str(pdf_path))
    pages = []
    for page in reader.pages:
        text = page.extract_text()
        if text:
            pages.append(text)
    return "\n".join(pages)


def chunk_by_rule(text: str) -> list[dict]:
    """
    Divide el texto en chunks respetando los límites de regla.
    Cada chunk corresponde a una regla completa (ej: '702.49' incluye 702.49a, 702.49b...).
    Reglas muy cortas se agrupan con la siguiente para evitar chunks triviales.
    """
    matches = list(RULE_PATTERN.finditer(text))
    chunks = []

    for i, match in enumerate(matches):
        rule_id = match.group(1)
        start = match.start()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)

        rule_text = text[start:end].strip()

        # Ignorar chunks demasiado cortos (encabezados, números de página, etc.)
        if len(rule_text) < 30:
            continue

        chunks.append(
            {
                "chunk_id": f"{rule_id}__{start}",
                "rule_id": rule_id,
                "section": get_section(rule_id),
                "text": rule_text,
                "source": "Magic Comprehensive Rules 2026-04-17",
            }
        )

    return chunks


def ingest(pdf_path: Path, embedding_model: str, batch_size: int) -> None:
    if not pdf_path.exists():
        print(f"[ERROR] PDF no encontrado: {pdf_path}", file=sys.stderr)
        sys.exit(1)

    print(f"[1/4] Extrayendo texto de {pdf_path.name}...")
    text = extract_text_from_pdf(pdf_path)
    print(f"      {len(text):,} caracteres extraídos.")

    print("[2/4] Dividiendo en chunks por regla...")
    chunks = chunk_by_rule(text)
    print(f"      {len(chunks)} chunks generados.")

    print("[3/4] Conectando con ChromaDB y configurando embeddings...")
    VECTOR_STORE_PATH.mkdir(parents=True, exist_ok=True)

    client = chromadb.PersistentClient(path=str(VECTOR_STORE_PATH))

    print(f"      Cargando modelo de embeddings: {embedding_model}")
    ef = embedding_functions.SentenceTransformerEmbeddingFunction(
        model_name=embedding_model,
    )

    # Si ya existe la colección, la eliminamos para re-ingestar limpio
    existing = [c.name for c in client.list_collections()]
    if COLLECTION_NAME in existing:
        print(f"      Colección '{COLLECTION_NAME}' existente eliminada para re-ingesta.")
        client.delete_collection(COLLECTION_NAME)

    collection = client.create_collection(
        name=COLLECTION_NAME,
        embedding_function=ef,
        metadata={"hnsw:space": "cosine"},
    )

    print("[4/4] Generando embeddings e indexando (puede tardar unos minutos)...")
    # Procesamos en lotes para controlar memoria/tiempo en CPU local
    for i in range(0, len(chunks), batch_size):
        batch = chunks[i : i + batch_size]
        collection.add(
            ids=[c["chunk_id"] for c in batch],
            documents=[c["text"] for c in batch],
            metadatas=[
                {
                    "chunk_id": c["chunk_id"],
                    "rule_id": c["rule_id"],
                    "section": c["section"],
                    "source": c["source"],
                }
                for c in batch
            ],
        )
        print(f"      Lote {i // batch_size + 1}/{-(-len(chunks) // batch_size)} indexado.")

    print(f"\n✓ Ingesta completada. {len(chunks)} reglas indexadas en '{VECTOR_STORE_PATH}'.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Ingesta el reglamento de Magic en ChromaDB.")
    parser.add_argument(
        "--pdf",
        type=Path,
        default=Path(__file__).parent.parent / "data" / "reglas.pdf",
        help="Ruta al PDF del reglamento (default: data/reglas.pdf)",
    )
    parser.add_argument(
        "--embedding-model",
        type=str,
        default=DEFAULT_EMBEDDING_MODEL,
        help=(
            "Modelo sentence-transformers a usar. "
            "Default: all-MiniLM-L6-v2"
        ),
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=80,
        help="Tamano de lote para indexado (default: 80)",
    )
    args = parser.parse_args()
    ingest(args.pdf, args.embedding_model, args.batch_size)
