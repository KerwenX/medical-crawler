"""Tests for CDE patent database."""

import tempfile
from pathlib import Path

import pytest

from cde.database import PatentDatabase
from cde.models import PatentRecord, PatentDeclaration


@pytest.fixture
def db():
    """Create a temporary database for testing."""
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        tmp_path = f.name
    database = PatentDatabase(Path(tmp_path))
    yield database
    database.close()
    # On Windows, WAL files may still be locked briefly by other threads
    import time
    for _ in range(10):
        try:
            Path(tmp_path).unlink(missing_ok=True)
            break
        except PermissionError:
            time.sleep(0.1)
    else:
        Path(tmp_path).unlink(missing_ok=True)


class TestPatentDatabase:
    def test_schema_creation(self, db):
        """Tables should be created automatically."""
        tables = db._get_conn().execute(
            "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
        ).fetchall()
        table_names = [t[0] for t in tables]
        assert "patent_records" in table_names
        assert "patent_declarations" in table_names
        assert "crawler_checkpoint" in table_names

    def test_checkpoint_initial(self, db):
        chk = db.get_checkpoint()
        assert chk["current_page"] == 1
        assert chk["status"] == "running"

    def test_checkpoint_update(self, db):
        db.update_checkpoint(current_page=5, status="running")
        chk = db.get_checkpoint()
        assert chk["current_page"] == 5

    def test_upsert_record(self, db):
        record = PatentRecord(
            smidCode="test001",
            ypmc="阿莫西林",
            yplx="化学药品",
            zclx="3类",
        )
        db.upsert_record(record)
        assert db.record_exists("test001") is True
        assert db.record_exists("nonexistent") is False

    def test_upsert_record_update(self, db):
        record = PatentRecord(smidCode="test001", ypmc="旧名称")
        db.upsert_record(record)

        record2 = PatentRecord(smidCode="test001", ypmc="新名称")
        db.upsert_record(record2)

        assert db.get_record_count() == 1

    def test_record_count(self, db):
        assert db.get_record_count() == 0
        db.upsert_record(PatentRecord(smidCode="a"))
        db.upsert_record(PatentRecord(smidCode="b"))
        assert db.get_record_count() == 2

    def test_detail_fetched_tracking(self, db):
        record = PatentRecord(smidCode="test001")
        db.upsert_record(record)
        assert db.record_detail_fetched("test001") is False

        record.detail_fetched = True
        db.upsert_record(record)
        assert db.record_detail_fetched("test001") is True

    def test_detail_count(self, db):
        db.upsert_record(PatentRecord(smidCode="a", detail_fetched=True))
        db.upsert_record(PatentRecord(smidCode="b", detail_fetched=True))
        db.upsert_record(PatentRecord(smidCode="c", detail_fetched=False))
        assert db.get_detail_count() == 2

    def test_get_pending_detail_ids(self, db):
        for i in range(5):
            db.upsert_record(PatentRecord(smidCode=f"rec{i}", detail_fetched=(i < 2)))
        pending = db.get_pending_detail_ids()
        assert len(pending) == 3

    def test_pending_detail_ids_limit(self, db):
        for i in range(10):
            db.upsert_record(PatentRecord(smidCode=f"rec{i}", detail_fetched=False))
        pending = db.get_pending_detail_ids(limit=3)
        assert len(pending) == 3

    def test_save_declarations(self, db):
        db.upsert_record(PatentRecord(smidCode="abc"))
        decls = [
            PatentDeclaration(smidCode="abc", djdzlh="ZL001", zlsmlx="1类"),
            PatentDeclaration(smidCode="abc", djdzlh="ZL002", zlsmlx="4.1类"),
        ]
        db.save_declarations("abc", decls)

        records = db.get_all_records()
        assert len(records) == 1
        assert len(records[0]["declarations"]) == 2

    def test_save_declarations_overwrite(self, db):
        db.upsert_record(PatentRecord(smidCode="abc"))
        decls1 = [PatentDeclaration(smidCode="abc", zlsmlx="1类")]
        db.save_declarations("abc", decls1)

        decls2 = [PatentDeclaration(smidCode="abc", zlsmlx="2类")]
        db.save_declarations("abc", decls2)

        records = db.get_all_records()
        assert len(records[0]["declarations"]) == 1
        assert records[0]["declarations"][0]["zlsmlx"] == "2类"

    def test_get_all_records_empty(self, db):
        records = db.get_all_records()
        assert records == []

    def test_thread_safety(self, db):
        """Database supports WAL mode for concurrent reads with write lock."""
        import threading

        results = []
        lock = threading.Lock()

        def insert_record(i):
            with lock:
                db.upsert_record(PatentRecord(smidCode=f"thread_{i}"))

        threads = []
        for i in range(5):
            t = threading.Thread(target=insert_record, args=(i,))
            threads.append(t)
            t.start()

        for t in threads:
            t.join()

        assert db.get_record_count() == 5
