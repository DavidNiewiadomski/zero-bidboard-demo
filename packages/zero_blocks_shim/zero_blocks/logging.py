from __future__ import annotations

import logging
import sys
from contextvars import ContextVar
from typing import Any

_log_context: ContextVar[dict[str, Any]] = ContextVar("log_context", default={})


def setup_logging(level: int = logging.INFO) -> None:
    logging.basicConfig(
        level=level,
        stream=sys.stdout,
        format="%(message)s",
    )


def bind_log_context(**kwargs: Any) -> None:
    current = dict(_log_context.get())
    current.update(kwargs)
    _log_context.set(current)


def get_logger(name: str) -> logging.Logger:
    class ContextAdapter(logging.LoggerAdapter):
        def process(self, msg: str, kwargs: dict[str, Any]) -> tuple[str, dict[str, Any]]:
            extra = kwargs.get("extra") or {}
            merged = {**_log_context.get(), **extra}
            if "event" in merged:
                kwargs.setdefault("extra", {})["event"] = merged.pop("event")
            payload = " ".join(f"{k}={v}" for k, v in sorted(merged.items()))
            return (f"{msg} {payload}".strip(), kwargs)

    return ContextAdapter(logging.getLogger(name), {})