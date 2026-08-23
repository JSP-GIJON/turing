import io
import json
import logging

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


def test_setup_logging_registers_logger_and_keeps_json_output():
    logger = setup_logging(name="mtg_helper.test")
    assert logger.name == "mtg_helper.test"
    assert logger.handlers
    assert isinstance(logger.handlers[0].formatter, JsonFormatter)
    assert get_trace_id() is None
