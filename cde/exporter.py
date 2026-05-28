"""Export patent data to Excel, CSV, and JSONL formats."""

import csv
import json
from pathlib import Path

from loguru import logger

from cde.constants import LIST_FIELDS, DETAIL_FIELDS, PATENT_FIELDS
from cde.database import PatentDatabase


def _safe_str(val) -> str:
    if val is None:
        return ""
    return str(val)


def export_to_excel(db: PatentDatabase, output_path: Path):
    """Export all data to an Excel file with separate sheets."""
    try:
        import openpyxl
    except ImportError:
        logger.error("openpyxl not installed. Install with: pip install openpyxl")
        return

    records = db.get_all_records()
    logger.info(f"Exporting {len(records)} records to Excel...")

    wb = openpyxl.Workbook()

    # Sheet 1: Records overview
    ws_records = wb.active
    ws_records.title = "专利登记信息"

    list_headers = list(LIST_FIELDS.values())
    detail_headers = [h for h in DETAIL_FIELDS.values() if h]
    all_headers = list_headers + detail_headers
    ws_records.append(all_headers)

    for rec in records:
        row = [_safe_str(rec.get(f, "")) for f in LIST_FIELDS]
        row += [_safe_str(rec.get(f, "")) for f in DETAIL_FIELDS]
        ws_records.append(row)

    # Sheet 2: Patent declarations
    ws_decl = wb.create_sheet("专利声明")
    decl_headers = ["记录ID"] + list(PATENT_FIELDS.values())
    ws_decl.append(decl_headers)

    for rec in records:
        for decl in rec.get("declarations", []):
            row = [decl.get("smidCode", "")]
            row += [_safe_str(decl.get(f, "")) for f in PATENT_FIELDS]
            ws_decl.append(row)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(str(output_path))
    logger.info(f"Excel exported to: {output_path}")


def export_to_csv(db: PatentDatabase, output_dir: Path):
    """Export data to CSV files."""
    records = db.get_all_records()
    logger.info(f"Exporting {len(records)} records to CSV...")

    output_dir.mkdir(parents=True, exist_ok=True)

    # Records CSV
    records_path = output_dir / "patent_records.csv"
    with open(records_path, "w", newline="", encoding="utf-8-sig") as f:
        fields = list(LIST_FIELDS.keys()) + [k for k in DETAIL_FIELDS.keys() if k]
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for rec in records:
            row = {k: _safe_str(rec.get(k, "")) for k in fields}
            writer.writerow(row)
    logger.info(f"CSV records: {records_path}")

    # Declarations CSV
    decl_path = output_dir / "patent_declarations.csv"
    with open(decl_path, "w", newline="", encoding="utf-8-sig") as f:
        decl_fields = ["smidCode"] + list(PATENT_FIELDS.keys())
        writer = csv.DictWriter(f, fieldnames=decl_fields)
        writer.writeheader()
        for rec in records:
            for decl in rec.get("declarations", []):
                row = {k: _safe_str(decl.get(k, "")) for k in decl_fields}
                writer.writerow(row)
    logger.info(f"CSV declarations: {decl_path}")


def export_to_jsonl(db: PatentDatabase, output_dir: Path):
    """Export data to JSONL format."""
    records = db.get_all_records()
    logger.info(f"Exporting {len(records)} records to JSONL...")

    output_dir.mkdir(parents=True, exist_ok=True)

    jsonl_path = output_dir / "patent_data.jsonl"
    with open(jsonl_path, "w", encoding="utf-8") as f:
        for rec in records:
            # Remove internal fields
            for key in ["id", "created_at"]:
                rec.pop(key, None)
            for decl in rec.get("declarations", []):
                decl.pop("id", None)
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    logger.info(f"JSONL exported to: {jsonl_path}")


def export_all(db: PatentDatabase, output_dir: Path):
    """Export to all supported formats."""
    timestamp = None
    try:
        from datetime import datetime
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    except Exception:
        pass

    export_dir = output_dir / (f"export_{timestamp}" if timestamp else "export")
    export_dir.mkdir(parents=True, exist_ok=True)

    try:
        export_to_excel(db, export_dir / "cde_patent_data.xlsx")
    except Exception as e:
        logger.warning(f"Excel export failed: {e}")

    try:
        export_to_csv(db, export_dir)
    except Exception as e:
        logger.warning(f"CSV export failed: {e}")

    try:
        export_to_jsonl(db, export_dir)
    except Exception as e:
        logger.warning(f"JSONL export failed: {e}")

    logger.info(f"All exports complete. Output directory: {export_dir}")
