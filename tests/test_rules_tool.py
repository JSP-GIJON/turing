"""
Tests para tools/search_rules.py

Hay dos niveles de test:
- Unit (mock): no requieren ChromaDB ni OpenAI API. Siempre ejecutables.
- Integration: requieren haber ejecutado ingest_rules.py primero.
  Se saltan automáticamente si vector_store/ no existe.
"""

import pytest
from pathlib import Path
from unittest.mock import MagicMock, patch


# ── Helpers ────────────────────────────────────────────────────────────────────

VECTOR_STORE_PATH = Path(__file__).parent.parent / "vector_store"


def vector_store_available() -> bool:
    return VECTOR_STORE_PATH.exists() and any(VECTOR_STORE_PATH.iterdir())


# ── Unit tests (siempre ejecutables) ──────────────────────────────────────────

class TestSearchRulesUnit:

    def test_returns_list(self, mocker):
        """search_rules devuelve una lista."""
        mock_collection = MagicMock()
        mock_collection.query.return_value = {
            "documents": [["702.49a Ninjutsu is an activated ability..."]],
            "metadatas": [[{"rule_id": "702.49", "section": "Keyword Abilities", "source": "Magic Comprehensive Rules 2026-04-17"}]],
            "distances": [[0.2]],
        }

        import tools.search_rules as sr
        mocker.patch.object(sr, "_get_collection", return_value=mock_collection)
        # Reset singleton
        sr._collection = None

        with patch.object(sr, "_get_collection", return_value=mock_collection):
            results = sr.search_rules("ninjutsu", n_results=1)

        assert isinstance(results, list)
        assert len(results) == 1

    def test_result_has_required_keys(self, mocker):
        """Cada resultado tiene las claves que el agente necesita."""
        mock_collection = MagicMock()
        mock_collection.query.return_value = {
            "documents": [["510.4 If at least one attacking..."]],
            "metadatas": [[{"rule_id": "510.4", "section": "Turn Structure", "source": "Magic Comprehensive Rules 2026-04-17"}]],
            "distances": [[0.3]],
        }

        import tools.search_rules as sr
        with patch.object(sr, "_get_collection", return_value=mock_collection):
            results = sr.search_rules("first strike combat damage step")

        result = results[0]
        assert "rule_id" in result
        assert "section" in result
        assert "text" in result
        assert "score" in result
        assert "source" in result

    def test_score_is_between_0_and_1(self, mocker):
        """El score de similitud coseno está en [0, 1]."""
        mock_collection = MagicMock()
        mock_collection.query.return_value = {
            "documents": [["some rule text"]],
            "metadatas": [[{"rule_id": "100.1", "section": "Game Concepts", "source": "Magic Comprehensive Rules 2026-04-17"}]],
            "distances": [[0.5]],  # distancia coseno 0.5 → score 0.75
        }

        import tools.search_rules as sr
        with patch.object(sr, "_get_collection", return_value=mock_collection):
            results = sr.search_rules("test query")

        assert 0.0 <= results[0]["score"] <= 1.0

    def test_results_sorted_by_score_descending(self, mocker):
        """Los resultados vienen ordenados de mayor a menor score."""
        mock_collection = MagicMock()
        mock_collection.query.return_value = {
            "documents": [["rule A", "rule B", "rule C"]],
            "metadatas": [[
                {"rule_id": "100.1", "section": "Game Concepts", "source": "src"},
                {"rule_id": "200.1", "section": "Parts of a Card", "source": "src"},
                {"rule_id": "300.1", "section": "Card Types", "source": "src"},
            ]],
            "distances": [[0.8, 0.2, 0.5]],  # scores: 0.6, 0.9, 0.75
        }

        import tools.search_rules as sr
        with patch.object(sr, "_get_collection", return_value=mock_collection):
            results = sr.search_rules("test")

        scores = [r["score"] for r in results]
        assert scores == sorted(scores, reverse=True)

    def test_n_results_passed_to_collection(self, mocker):
        """n_results se pasa correctamente a ChromaDB."""
        mock_collection = MagicMock()
        mock_collection.query.return_value = {
            "documents": [[]], "metadatas": [[]], "distances": [[]]
        }

        import tools.search_rules as sr
        with patch.object(sr, "_get_collection", return_value=mock_collection):
            sr.search_rules("mana", n_results=3)

        call_kwargs = mock_collection.query.call_args
        assert call_kwargs.kwargs["n_results"] == 3

    def test_emits_candidate_and_selected_chunk_logs(self, mocker):
        """search_rules registra chunks recuperados por candidato y chunks finales seleccionados."""
        mock_collection = MagicMock()
        mock_collection.query.return_value = {
            "documents": [["702.20b Attacking doesn't cause creatures with vigilance to tap."]],
            "metadatas": [[{
                "rule_id": "702.20b",
                "section": "Additional Rules",
                "source": "Magic Comprehensive Rules 2026-04-17",
                "chunk_id": "702.20__99",
            }]],
            "distances": [[0.1]],
        }

        import tools.search_rules as sr
        mocker.patch.object(sr, "_get_collection", return_value=mock_collection)
        info_spy = mocker.patch.object(sr.logger, "info")

        sr.search_rules("vigilance", n_results=3)

        events = [call.kwargs["extra"]["event"] for call in info_spy.call_args_list if "extra" in call.kwargs]
        assert "rules_search_candidate_results" in events
        assert "rules_search_completed" in events

        completed_payloads = [
            call.kwargs["extra"]
            for call in info_spy.call_args_list
            if call.kwargs.get("extra", {}).get("event") == "rules_search_completed"
        ]
        assert completed_payloads
        selected_chunks = completed_payloads[-1]["selected_chunks"]
        assert selected_chunks
        assert selected_chunks[0]["rule_id"] == "702.20b"
        assert selected_chunks[0]["chunk_id"] == "702.20__99"


# ── Integration tests (requieren vector_store/ generado) ──────────────────────

@pytest.mark.skipif(
    not vector_store_available(),
    reason="vector_store/ no existe. Ejecuta: python ingestion/ingest_rules.py",
)
class TestSearchRulesIntegration:

    def test_query_mana_returns_results(self):
        """Una consulta sobre mana devuelve resultados relevantes."""
        from tools.search_rules import search_rules
        results = search_rules("how does mana work", n_results=3)
        assert len(results) > 0

    def test_query_first_strike_returns_rule_702(self):
        """La búsqueda de first strike debe priorizar reglas 7xx en top resultados."""
        from tools.search_rules import search_rules
        results = search_rules("first strike combat damage", n_results=5)
        rule_ids = [r["rule_id"] for r in results]
        assert any(rid.startswith("7") for rid in rule_ids[:3]), (
            f"Se esperaba al menos una regla 7xx en top-3, obtenidas: {rule_ids}"
        )

    def test_query_turn_structure_returns_rule_500(self):
        """La búsqueda de fases del turno debe recuperar reglas 5xx."""
        from tools.search_rules import search_rules
        results = search_rules("phases of a turn upkeep draw main combat", n_results=5)
        rule_ids = [r["rule_id"] for r in results]
        assert any(rid.startswith("5") for rid in rule_ids), (
            f"Se esperaba al menos una regla 5xx, obtenidas: {rule_ids}"
        )

    @pytest.mark.parametrize(
        "query,expected_prefixes",
        [
            ("vigilance", ("702.20", "702")),
            ("mana pool empties", ("106.4", "106")),
            ("creature toughness 0", ("704.5", "704")),
            ("cast sorcery timing", ("307", "117")),
        ],
    )
    def test_regression_rules_queries_top3(self, query, expected_prefixes):
        """Consultas canónicas deben recuperar reglas esperadas entre los primeros resultados."""
        from tools.search_rules import search_rules

        results = search_rules(query, n_results=5)
        top_rule_ids = [r["rule_id"] for r in results[:3]]
        assert any(
            any(rule_id.startswith(prefix) for prefix in expected_prefixes)
            for rule_id in top_rule_ids
        ), f"Query '{query}' no recuperó reglas esperadas en top-3. Top: {top_rule_ids}"

    def test_spanish_turn_structure_query_prioritizes_500_rule(self):
        """La pregunta en español sobre las fases del turno debe recuperar la regla estructural 500."""
        from tools.search_rules import search_rules
        results = search_rules("¿Cuáles son las fases de un turno?", n_results=10)
        rule_ids = [r["rule_id"] for r in results]
        assert any(rid.startswith("500") for rid in rule_ids[:5]), (
            f"Se esperaba una regla 500.x en los primeros resultados, obtenidas: {rule_ids}"
        )

    def test_all_results_have_valid_rule_id_format(self):
        """Todos los rule_id tienen el formato correcto NNN o NNN.N."""
        import re
        from tools.search_rules import search_rules
        results = search_rules("ninjutsu attacking creature", n_results=5)
        pattern = re.compile(r"^\d{3,}(\.\d+[a-z]?)?$")
        for r in results:
            assert pattern.match(r["rule_id"]), f"rule_id inválido: {r['rule_id']}"
