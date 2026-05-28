"""Tests for CheckpointManager — save/load roundtrip."""

import json
from pathlib import Path

from core.queue.checkpoint import CheckpointManager
from schemas.common import RunState, UrlItem, UrlProgress, PageTypeEnum


class TestCheckpointManager:
    def test_save_and_load_run_state(self, tmp_path: Path):
        state_dir = tmp_path / "state"
        cm = CheckpointManager(state_dir)
        state = RunState(site_name="test_site", urls_discovered=100, urls_fetched=50)
        cm.save_run_state(state)

        loaded = cm.load_run_state()
        assert loaded is not None
        assert loaded.site_name == "test_site"
        assert loaded.urls_discovered == 100
        assert loaded.urls_fetched == 50

    def test_load_nonexistent_returns_none(self, tmp_path: Path):
        cm = CheckpointManager(tmp_path / "empty")
        assert cm.load_run_state() is None

    def test_save_and_load_queue(self, tmp_path: Path):
        cm = CheckpointManager(tmp_path / "state")
        items = [
            UrlItem(url="https://example.com/a", priority=0),
            UrlItem(url="https://example.com/b", priority=1),
        ]
        cm.save_queue_snapshot(items)

        loaded = cm.load_queue_snapshot()
        assert len(loaded) == 2
        assert loaded[0].url == "https://example.com/a"
        assert loaded[1].url == "https://example.com/b"

    def test_load_queue_empty(self, tmp_path: Path):
        cm = CheckpointManager(tmp_path / "state")
        items = cm.load_queue_snapshot()
        assert items == []

    def test_save_and_load_url_progress(self, tmp_path: Path):
        cm = CheckpointManager(tmp_path / "state")
        records = [
            UrlProgress(url="https://example.com/a", canonical_url="https://example.com/a", status="fetched"),
            UrlProgress(url="https://example.com/b", canonical_url="https://example.com/b", status="parsed"),
        ]
        cm.save_url_progress(records)

        loaded = cm.load_url_progress()
        assert len(loaded) == 2
        assert loaded["https://example.com/a"].status == "fetched"
        assert loaded["https://example.com/b"].status == "parsed"

    def test_list_runs(self, tmp_path: Path):
        run_dir = tmp_path / "outputs" / "20250101_120000" / "state"
        run_dir.mkdir(parents=True, exist_ok=True)
        state = RunState(site_name="test", urls_discovered=50)
        cm = CheckpointManager(run_dir)
        cm.save_run_state(state)

        cm2 = CheckpointManager(tmp_path)
        runs = cm2.list_runs(tmp_path / "outputs")
        assert len(runs) >= 1
