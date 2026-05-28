"""Tests for CsvWriter."""

import csv
from pathlib import Path

from core.output.csv_writer import CsvWriter


class TestCsvWriter:
    def test_write_rows(self, tmp_path: Path):
        fields = [("name", "名称"), ("age", "年龄")]
        path = tmp_path / "test.csv"
        writer = CsvWriter(path, fields, max_rows=10)
        writer.write({"name": "张三", "age": "30"})
        writer.write({"name": "李四", "age": "25"})
        assert writer.count() == 2

        with open(path, "r", encoding="utf-8-sig") as f:
            reader = csv.reader(f)
            rows = list(reader)
        assert rows[0] == ["名称", "年龄"]
        assert rows[1] == ["张三", "30"]
        assert rows[2] == ["李四", "25"]

    def test_respects_max_rows(self, tmp_path: Path):
        fields = [("name", "名称")]
        path = tmp_path / "limited.csv"
        writer = CsvWriter(path, fields, max_rows=2)
        for i in range(5):
            writer.write({"name": f"item{i}"})
        assert writer.count() == 2
        assert writer.is_full()

    def test_list_cells_joined(self, tmp_path: Path):
        fields = [("name", "名称"), ("items", "项目")]
        path = tmp_path / "list.csv"
        writer = CsvWriter(path, fields, max_rows=10)
        writer.write({"name": "test", "items": ["a", "b", "c"]})
        with open(path, "r", encoding="utf-8-sig") as f:
            rows = list(csv.reader(f))
        assert "a, b, c" in rows[1][1]
