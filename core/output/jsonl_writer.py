"""JSONL writer — append-mode, one JSON line per entity.

Thread-safe. Uses orjson for fast serialization.
"""

from __future__ import annotations

import threading
from pathlib import Path
from typing import Any

import orjson


class JsonlWriter:
    """Thread-safe JSONL appender.

    Each write() call immediately flushes to disk, ensuring data
    is not lost on crash. Entity data is serialized via orjson.
    """

    def __init__(self, path: Path, entity_type: str):
        self._path = path
        self.entity_type = entity_type
        self._count = 0
        self._lock = threading.Lock()
        path.parent.mkdir(parents=True, exist_ok=True)

    def write(self, entity: dict[str, Any]) -> None:
        """Write one entity as a JSONL line."""
        line = orjson.dumps(entity, option=orjson.OPT_APPEND_NEWLINE)
        with self._lock:
            with open(self._path, "ab") as f:
                f.write(line)
            self._count += 1

    def write_model(self, model: Any) -> None:
        """Write a Pydantic model as JSONL."""
        data = model.model_dump(mode="json")
        self.write(data)

    def count(self) -> int:
        with self._lock:
            return self._count

    @property
    def path(self) -> Path:
        return self._path
