import io
import json
import logging
import uuid

from logging_utils import JsonFormatter, get_trace_id, set_trace_id, setup_logging


def test_json_formatter_emits_valid_json_and_trace_id():
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    handler.setFormatter(JsonFormatter())

    logger = logging.getLogger("mtg_helper.tests")
    logger.handlers = []
    logger.setLevel(logging.INFO)
    logger.propagate = False
    logger.addHandler(handler)

    set_trace_id("trace-123")
    logger.info("event test", extra={"event": "request_received", "component": "api"})

    raw = stream.getvalue().strip()
    payload = json.loads(raw)

    assert payload["level"] == "INFO"
    assert payload["message"] == "event test"
    assert payload["event"] == "request_received"
    assert payload["component"] == "api"
    assert payload["trace_id"] == "trace-123"

    set_trace_id(None)


def test_setup_logging_registers_logger_and_writes_json_file(tmp_path, monkeypatch):
    log_file = tmp_path / "events.jsonl"
    monkeypatch.setenv("MTG_JSON_LOG_PATH", str(log_file))

    logger_name = f"mtg_helper.test.{uuid.uuid4().hex}"
    logger = setup_logging(name=logger_name)
    logger.info("persisted_event", extra={"event": "test_event", "component": "test"})

    assert logger.name == logger_name
    assert logger.handlers
    assert isinstance(logger.handlers[0].formatter, JsonFormatter)
    assert log_file.exists()

    content = log_file.read_text(encoding="utf-8").strip()
    assert content
    payload = json.loads(content.splitlines()[-1])
    assert payload["message"] == "persisted_event"
    assert payload["event"] == "test_event"
    assert payload["component"] == "test"
    assert get_trace_id() is None


def test_json_formatter_includes_retrieval_trace_fields():
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    handler.setFormatter(JsonFormatter())

    logger = logging.getLogger("mtg_helper.tests.retrieval")
    logger.handlers = []
    logger.setLevel(logging.INFO)
    logger.propagate = False
    logger.addHandler(handler)

    logger.info(
        "rules_search_completed",
        extra={
            "event": "rules_search_completed",
            "component": "search_rules",
            "query": "vigilance",
            "query_candidate": "vigilance attacking does not cause creature to tap",
            "candidate_queries": ["vigilance", "vigilance attacking does not cause creature to tap"],
            "is_turn_query": False,
            "rule_ids": ["702.20b"],
            "fallback_rule_ids": [],
            "retrieved_chunks": [{"chunk_id": "702.20__123", "rule_id": "702.20b", "score": 0.99}],
            "selected_chunks": [{"chunk_id": "702.20__123", "rule_id": "702.20b", "score": 0.99}],
            "status": "success",
        },
    )

    payload = json.loads(stream.getvalue().strip())
    assert payload["query_candidate"].startswith("vigilance")
    assert payload["candidate_queries"][0] == "vigilance"
    assert payload["is_turn_query"] is False
    assert payload["retrieved_chunks"][0]["chunk_id"] == "702.20__123"
    assert payload["selected_chunks"][0]["rule_id"] == "702.20b"


def test_setup_logging_classifies_logs_by_category(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    logger_name = "mtg_helper.tools.search_rules"
    logger = setup_logging(name=logger_name)
    logger.info("rules_event", extra={"event": "rules_search_started", "component": "search_rules"})

    rules_file = tmp_path / "logs" / "rules.jsonl"
    assert rules_file.exists()

    payload = json.loads(rules_file.read_text(encoding="utf-8").strip().splitlines()[-1])
    assert payload["category"] == "rules"
    assert payload["event"] == "rules_search_started"
