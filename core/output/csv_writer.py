"""CSV writer — bounded output for spot-checking and manual review.

Limits rows per file to prevent gigabyte CSVs.
"""

from __future__ import annotations

import csv
import threading
from pathlib import Path
from typing import Any, Sequence


class CsvWriter:
    """Bounded CSV writer for manual sampling.

    Once max_rows is reached, further writes are silently dropped.
    """

    def __init__(
        self,
        path: Path,
        fields: Sequence[tuple[str, str]],  # [(field_name, zh_label), ...]
        max_rows: int = 1000,
    ):
        self._path = path
        self._field_names = [f[0] for f in fields]
        self._field_labels = [f[1] for f in fields]
        self._max_rows = max_rows
        self._count = 0
        self._lock = threading.Lock()
        self._initialized = False

    def _init_file(self) -> None:
        path = self._path
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            writer.writerow(self._field_labels)

    def write(self, row: dict[str, Any]) -> None:
        with self._lock:
            if self._count >= self._max_rows:
                return
            if not self._initialized:
                self._init_file()
                self._initialized = True
            values = [row.get(k, "") for k in self._field_names]
            # Serialize list values as comma-joined strings
            values = [
                ", ".join(v) if isinstance(v, list) else v
                for v in values
            ]
            with open(self._path, "a", newline="", encoding="utf-8-sig") as f:
                writer = csv.writer(f)
                writer.writerow(values)
            self._count += 1

    def is_full(self) -> bool:
        with self._lock:
            return self._count >= self._max_rows

    def count(self) -> int:
        with self._lock:
            return self._count
