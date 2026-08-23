from __future__ import annotations

import json
import logging
import uuid
from contextvars import ContextVar
from datetime import datetime, timezone

TRACE_ID: ContextVar[str | None] = ContextVar("mtg_trace_id", default=None)


class JsonFormatter(logging.Formatter):
    """Formatter that emits JSON log lines with a trace_id if available."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, object] = {
            "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }

        trace_id = getattr(record, "trace_id", None) or get_trace_id()
        if trace_id is not None:
            payload["trace_id"] = trace_id

        for key in (
            "event",
            "component",
            "query",
            "route",
            "n_results",
            "rule_ids",
            "hit_count",
            "latency_ms",
            "status",
            "path",
            "method",
            "error",
        ):
            value = getattr(record, key, None)
            if value is not None:
                payload[key] = value

        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)

        return json.dumps(payload, ensure_ascii=False, default=str)


def setup_logging(name: str = "mtg_helper", level: int = logging.INFO) -> logging.Logger:
    logger = logging.getLogger(name)
    logger.setLevel(level)
    logger.propagate = False

    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(JsonFormatter())
        logger.addHandler(handler)

    return logger


def bind_trace_id(trace_id: str | None = None) -> tuple[str, object]:
    trace_id = trace_id or uuid.uuid4().hex[:12]
    token = TRACE_ID.set(trace_id)
    return trace_id, token


def clear_trace_id(token: object | None = None) -> None:
    if token is not None:
        TRACE_ID.reset(token)
    else:
        TRACE_ID.set(None)


def get_trace_id() -> str | None:
    return TRACE_ID.get()


def set_trace_id(trace_id: str | None) -> object:
    return TRACE_ID.set(trace_id)
