"""Tests for JsonlWriter."""

import json
from pathlib import Path

from core.output.jsonl_writer import JsonlWriter


class TestJsonlWriter:
    def test_write_and_read_back(self, tmp_path: Path):
        path = tmp_path / "test.jsonl"
        writer = JsonlWriter(path, "disease")

        writer.write({"name": "高血压", "type": "disease"})
        writer.write({"name": "糖尿病", "type": "disease"})
        assert writer.count() == 2

        # Read back
        lines = path.read_text(encoding="utf-8").strip().split("\n")
        assert len(lines) == 2
        d1 = json.loads(lines[0])
        assert d1["name"] == "高血压"
        d2 = json.loads(lines[1])
        assert d2["name"] == "糖尿病"

    def test_empty_file_starts_from_zero(self, tmp_path: Path):
        path = tmp_path / "empty.jsonl"
        writer = JsonlWriter(path, "test")
        assert writer.count() == 0


class TestJsonlWriterModel:
    def test_write_model(self, tmp_path: Path):
        from schemas.disease import DiseaseEntity
        path = tmp_path / "disease.jsonl"
        writer = JsonlWriter(path, "disease")
        entity = DiseaseEntity(standard_name="感冒")
        writer.write_model(entity)
        assert writer.count() == 1
        lines = path.read_text(encoding="utf-8").strip().split("\n")
        data = json.loads(lines[0])
        assert data["standard_name"] == "感冒"
        assert data["entity_type"] == "disease"
