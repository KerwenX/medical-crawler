"""SQLite database operations with checkpoint support."""

import sqlite3
from pathlib import Path

from cde.constants import CREATE_TABLES_SQL, INDEX_SQLS
from cde.models import PatentRecord, PatentDeclaration


class PatentDatabase:
    """SQLite database for patent records.

    Uses a single connection with check_same_thread=False, which is safe
    since the crawler runs in a single async event loop thread.
    """

    def __init__(self, db_path: Path):
        self.db_path = db_path
        self._connection: sqlite3.Connection | None = None
        self._ensure_schema()

    def _get_conn(self) -> sqlite3.Connection:
        """Lazy-init the SQLite connection."""
        if self._connection is None:
            self._connection = sqlite3.connect(str(self.db_path), check_same_thread=False)
            self._connection.execute("PRAGMA journal_mode=WAL")
            self._connection.execute("PRAGMA synchronous=NORMAL")
            self._connection.row_factory = sqlite3.Row
        return self._connection

    def _ensure_schema(self):
        """Create tables and indexes if they don't exist."""
        conn = sqlite3.connect(str(self.db_path))
        try:
            for sql in CREATE_TABLES_SQL:
                conn.execute(sql)
            for sql in INDEX_SQLS:
                conn.execute(sql)
            row = conn.execute("SELECT COUNT(*) FROM crawler_checkpoint").fetchone()
            if row[0] == 0:
                conn.execute(
                    "INSERT INTO crawler_checkpoint (current_page, status) VALUES (1, 'running')"
                )
            conn.commit()
        finally:
            conn.close()

    def get_checkpoint(self) -> dict:
        row = self._get_conn().execute(
            "SELECT * FROM crawler_checkpoint ORDER BY id DESC LIMIT 1"
        ).fetchone()
        if row:
            return dict(row)
        return {"current_page": 1, "total_pages": 0, "total_records": 0,
                "records_with_detail": 0, "status": "running"}

    def update_checkpoint(self, **kwargs):
        set_clause = ", ".join(f"{k}=?" for k in kwargs)
        set_clause += ", updated_at=CURRENT_TIMESTAMP"
        values = list(kwargs.values())
        c = self._get_conn()
        cursor = c.execute(f"UPDATE crawler_checkpoint SET {set_clause}", values)
        c.commit()
        return cursor.rowcount

    def record_exists(self, smid_code: str) -> bool:
        row = self._get_conn().execute(
            "SELECT 1 FROM patent_records WHERE smidCode=?", (smid_code,)
        ).fetchone()
        return row is not None

    def record_detail_fetched(self, smid_code: str) -> bool:
        row = self._get_conn().execute(
            "SELECT detail_fetched FROM patent_records WHERE smidCode=?", (smid_code,)
        ).fetchone()
        return row is not None and row[0] == 1

    def upsert_record(self, record: PatentRecord):
        c = self._get_conn()
        c.execute(
            """INSERT INTO patent_records
               (smidCode, slh, ypmc, yplx, zclx, qymc, cbrq, cyrqymc, cyrpzwh, gksj,
                jx, gg, lxr, lxdh, txdz, dzyx, detail_fetched)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
               ON CONFLICT(smidCode) DO UPDATE SET
               slh=excluded.slh, ypmc=excluded.ypmc, yplx=excluded.yplx,
               zclx=excluded.zclx, qymc=excluded.qymc, cbrq=excluded.cbrq,
               cyrqymc=excluded.cyrqymc, cyrpzwh=excluded.cyrpzwh, gksj=excluded.gksj,
               jx=COALESCE(excluded.jx, patent_records.jx),
               gg=COALESCE(excluded.gg, patent_records.gg),
               lxr=COALESCE(excluded.lxr, patent_records.lxr),
               lxdh=COALESCE(excluded.lxdh, patent_records.lxdh),
               txdz=COALESCE(excluded.txdz, patent_records.txdz),
               dzyx=COALESCE(excluded.dzyx, patent_records.dzyx),
               detail_fetched=MAX(excluded.detail_fetched, patent_records.detail_fetched)
            """,
            (
                record.smidCode, record.slh, record.ypmc, record.yplx,
                record.zclx, record.qymc, record.cbrq, record.cyrqymc,
                record.cyrpzwh, record.gksj,
                record.jx, record.gg, record.lxr, record.lxdh,
                record.txdz, record.dzyx, int(record.detail_fetched),
            ),
        )
        c.commit()

    def save_declarations(self, smid_code: str, declarations: list[PatentDeclaration]):
        c = self._get_conn()
        c.execute("DELETE FROM patent_declarations WHERE smidCode=?", (smid_code,))
        for decl in declarations:
            c.execute(
                "INSERT INTO patent_declarations (smidCode, djdzlh, qlyqxbh, zlsmlx, bz) "
                "VALUES (?, ?, ?, ?, ?)",
                (smid_code, decl.djdzlh, decl.qlyqxbh, decl.zlsmlx, decl.bz),
            )
        c.commit()

    def get_pending_detail_ids(self, limit: int = 100) -> list[str]:
        rows = self._get_conn().execute(
            "SELECT smidCode FROM patent_records WHERE detail_fetched=0 LIMIT ?",
            (limit,),
        ).fetchall()
        return [row[0] for row in rows]

    def get_all_records(self) -> list[dict]:
        c = self._get_conn()
        rows = c.execute("SELECT * FROM patent_records").fetchall()
        result = []
        for row in rows:
            record = dict(row)
            decl_rows = c.execute(
                "SELECT * FROM patent_declarations WHERE smidCode=?",
                (record["smidCode"],),
            ).fetchall()
            record["declarations"] = [dict(d) for d in decl_rows]
            result.append(record)
        return result

    def get_record_count(self) -> int:
        row = self._get_conn().execute("SELECT COUNT(*) FROM patent_records").fetchone()
        return row[0] if row else 0

    def get_detail_count(self) -> int:
        row = self._get_conn().execute(
            "SELECT COUNT(*) FROM patent_records WHERE detail_fetched=1"
        ).fetchone()
        return row[0] if row else 0

    def get_page_record_ids(self, page: int, page_size: int = 10) -> list[str]:
        offset = (page - 1) * page_size
        rows = self._get_conn().execute(
            "SELECT smidCode FROM patent_records ORDER BY id LIMIT ? OFFSET ?",
            (page_size, offset),
        ).fetchall()
        return [row[0] for row in rows]

    def close(self):
        if self._connection:
            self._connection.close()
            self._connection = None
