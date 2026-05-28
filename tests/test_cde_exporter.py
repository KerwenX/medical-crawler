"""Tests for CDE data exporter."""

import tempfile
from pathlib import Path

import pytest

from cde.database import PatentDatabase
from cde.exporter import export_to_csv, export_to_jsonl
from cde.models import PatentRecord, PatentDeclaration


@pytest.fixture
def db_with_data():
    """Create a database with test data."""
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        tmp_path = f.name
    database = PatentDatabase(Path(tmp_path))

    for i in range(3):
        record = PatentRecord(
            smidCode=f"test{i:03d}",
            ypmc=f"药品{i}",
            yplx="化学药品",
            slh=f"CYHS{i:05d}",
            detail_fetched=True,
        )
        database.upsert_record(record)
        decls = [
            PatentDeclaration(smidCode=f"test{i:03d}", zlsmlx="1类", djdzlh=f"ZL{i}"),
        ]
        database.save_declarations(f"test{i:03d}", decls)

    yield database
    database.close()
    Path(tmp_path).unlink(missing_ok=True)


class TestExportCsv:
    def test_export_csv(self, db_with_data):
        with tempfile.TemporaryDirectory() as tmpdir:
            export_dir = Path(tmpdir)
            export_to_csv(db_with_data, export_dir)

            records_path = export_dir / "patent_records.csv"
            decl_path = export_dir / "patent_declarations.csv"

            assert records_path.exists()
            assert decl_path.exists()

            with open(records_path, "r", encoding="utf-8-sig") as f:
                lines = f.readlines()
                assert len(lines) == 4  # header + 3 records

            with open(decl_path, "r", encoding="utf-8-sig") as f:
                lines = f.readlines()
                assert len(lines) == 4  # header + 3 declarations

    def test_export_empty_db(self):
        with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
            tmp_path = f.name
        db = PatentDatabase(Path(tmp_path))
        with tempfile.TemporaryDirectory() as tmpdir:
            export_to_csv(db, Path(tmpdir))
            records_path = Path(tmpdir) / "patent_records.csv"
            with open(records_path, "r", encoding="utf-8-sig") as f:
                lines = f.readlines()
                assert len(lines) == 1  # header only
        db.close()
        Path(tmp_path).unlink(missing_ok=True)


class TestExportJsonl:
    def test_export_jsonl(self, db_with_data):
        with tempfile.TemporaryDirectory() as tmpdir:
            export_dir = Path(tmpdir)
            export_to_jsonl(db_with_data, export_dir)

            jsonl_path = export_dir / "patent_data.jsonl"
            assert jsonl_path.exists()

            import json
            with open(jsonl_path, "r", encoding="utf-8") as f:
                lines = f.readlines()
                assert len(lines) == 3
                for line in lines:
                    data = json.loads(line)
                    assert "ypmc" in data
                    assert "declarations" in data
                    assert len(data["declarations"]) == 1
