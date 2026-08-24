from __future__ import annotations

import json
import logging
import os
import uuid
from contextvars import ContextVar
from datetime import datetime, timezone
from pathlib import Path

TRACE_ID: ContextVar[str | None] = ContextVar("mtg_trace_id", default=None)
DEFAULT_JSON_LOG_PATH = "logs/mtg_helper.jsonl"


def infer_log_category(name: str | None = None, component: str | None = None) -> str:
    """Infer a stable log category from logger name or component."""
    candidate = (component or name or "").lower()
    if not candidate:
        return "general"

    category_map = {
        "api": ("api", "health"),
        "rules": ("rules", "rule", "retrieval", "vector", "search_rules"),
        "cards": ("cards", "card", "search_cards"),
        "errors": ("error", "exception", "critical"),
    }

    for category, tokens in category_map.items():
        if any(token in candidate for token in tokens):
            return category
    return "general"


def resolve_log_path(name: str | None = None, category: str | None = None, log_path: str | Path | None = None) -> Path:
    """Resolve the current JSONL destination for a logger."""
    if log_path is not None:
        return Path(log_path).expanduser()

    env_path = os.getenv("MTG_JSON_LOG_PATH")
    if env_path:
        return Path(env_path).expanduser()

    resolved_category = infer_log_category(name, category)
    if resolved_category == "general":
        return Path(DEFAULT_JSON_LOG_PATH).expanduser()
    return Path("logs") / f"{resolved_category}.jsonl"


class JsonFormatter(logging.Formatter):
    """Formatter that emits JSON log lines with a trace_id if available."""

    def format(self, record: logging.LogRecord) -> str:
        category = getattr(record, "category", None) or infer_log_category(record.name, getattr(record, "component", None))
        payload: dict[str, object] = {
            "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ"),
            "level": record.levelname,
            "logger": record.name,
            "category": category,
            "message": record.getMessage(),
        }

        trace_id = getattr(record, "trace_id", None) or get_trace_id()
        if trace_id is not None:
            payload["trace_id"] = trace_id

        for key in (
            "event",
            "component",
            "query",
            "query_candidate",
            "candidate_queries",
            "route",
            "n_results",
            "is_turn_query",
            "rule_ids",
            "fallback_rule_ids",
            "retrieved_chunks",
            "selected_chunks",
            "hit_count",
            "latency_ms",
            "requested_filters",
            "backend_filters",
            "local_filters",
            "normalized_filters",
            "unsupported_filters",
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


def setup_logging(name: str = "mtg_helper", level: int = logging.INFO, category: str | None = None, log_path: str | Path | None = None) -> logging.Logger:
    logger = logging.getLogger(name)
    logger.setLevel(level)
    logger.propagate = False

    resolved_category = category or infer_log_category(name)
    logger._mtg_log_category = resolved_category

    if not logger.handlers:
        formatter = JsonFormatter()

        stream_handler = logging.StreamHandler()
        stream_handler.setFormatter(formatter)
        logger.addHandler(stream_handler)

        file_path = resolve_log_path(name=name, category=resolved_category, log_path=log_path)
        file_path.parent.mkdir(parents=True, exist_ok=True)
        file_handler = logging.FileHandler(file_path, encoding="utf-8")
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)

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
