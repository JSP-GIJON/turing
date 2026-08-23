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
