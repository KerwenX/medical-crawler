"""Checkpoint manager — save/load run state and URL progress.

Uses JSON files for state persistence (no database).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

from loguru import logger

from schemas.common import RunState, UrlItem, UrlProgress


class CheckpointManager:
    """Persist and restore crawl state to allow resume after interruption.

    State directory layout per run:
        outputs/{run_id}/state/
            run_state.json
            queue_snapshot.jsonl
            seen_urls.txt
            url_progress.jsonl
    """

    def __init__(self, state_dir: Path):
        self._state_dir = state_dir
        state_dir.mkdir(parents=True, exist_ok=True)

    def save_run_state(self, state: RunState) -> None:
        """Write current run state to disk."""
        from datetime import datetime, timezone
        state.last_checkpoint_at = datetime.now(timezone.utc).isoformat()
        path = self._state_dir / "run_state.json"
        data = state.model_dump(mode="json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2, default=str)
        logger.debug(f"[checkpoint] run state saved: {state.site_name}")

    def load_run_state(self) -> RunState | None:
        """Load previously saved run state, or None."""
        path = self._state_dir / "run_state.json"
        if not path.exists():
            return None
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return RunState.model_validate(data)

    def save_queue_snapshot(self, items: list[UrlItem]) -> None:
        """Dump remaining queue items to disk."""
        path = self._state_dir / "queue_snapshot.jsonl"
        with open(path, "w", encoding="utf-8") as f:
            for item in items:
                f.write(json.dumps(item.model_dump(mode="json"), ensure_ascii=False) + "\n")
        logger.debug(f"[checkpoint] queue saved: {len(items)} items")

    def load_queue_snapshot(self) -> list[UrlItem]:
        """Load queue items from a previous checkpoint."""
        path = self._state_dir / "queue_snapshot.jsonl"
        if not path.exists():
            return []
        items = []
        with open(path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    items.append(UrlItem.model_validate(json.loads(line)))
        logger.info(f"[checkpoint] queue restored: {len(items)} items")
        return items

    def save_url_progress(self, progress_records: list[UrlProgress]) -> None:
        """Append URL progress records (append mode for incremental saves)."""
        path = self._state_dir / "url_progress.jsonl"
        with open(path, "a", encoding="utf-8") as f:
            for rec in progress_records:
                f.write(json.dumps(rec.model_dump(mode="json"), ensure_ascii=False) + "\n")

    def load_url_progress(self) -> dict[str, UrlProgress]:
        """Load all URL progress records and index by canonical URL."""
        path = self._state_dir / "url_progress.jsonl"
        if not path.exists():
            return {}
        result = {}
        with open(path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    rec = UrlProgress.model_validate(json.loads(line))
                    result[rec.canonical_url or rec.url] = rec
        logger.info(f"[checkpoint] url progress restored: {len(result)} records")
        return result

    def list_runs(self, output_root: Path) -> list[dict]:
        """List prior runs with their state."""
        runs = []
        if not output_root.exists():
            return runs
        for run_dir in sorted(output_root.iterdir(), reverse=True):
            if not run_dir.is_dir():
                continue
            state_file = run_dir / "state" / "run_state.json"
            if state_file.exists():
                try:
                    with open(state_file, "r", encoding="utf-8") as f:
                        data = json.load(f)
                    runs.append(data)
                except Exception:
                    continue
        return runs

    @property
    def state_dir(self) -> Path:
        return self._state_dir
