"""T1.2 清洗逻辑测试（合成数据，不碰真实数据）。"""
import sys
from datetime import datetime
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

import duckdb
from openpyxl import Workbook

from scripts.clean_data import build_clean, create_schema, cross_tab, load_raw, rule_counts
from src.schema import RAW_COLUMNS


def make_fixture(path):
    wb = Workbook()
    ws = wb.active
    ws.append([s.raw_name for s in RAW_COLUMNS])
    ws.append(["1001", "A001", "Product A", 2, datetime(2010, 12, 1), 1.5, "C123", "UK"])
    ws.append(["C1002", "A002", "Product B", -1, datetime(2010, 12, 2), 2.0, None, "France"])
    ws.append(["1003", "A003", None, 5, datetime(2010, 12, 3), 0, None, "UK"])
    wb.save(path)


def test_clean_pipeline(tmp_path):
    fixture = tmp_path / "f.xlsx"
    make_fixture(fixture)

    conn = duckdb.connect(":memory:")
    create_schema(conn)
    assert load_raw(conn, fixture) == 3
    assert build_clean(conn) == 3
    assert rule_counts(conn) == (1, 1, 1, 2)

    rows = conn.execute("SELECT Description, Revenue FROM transactions ORDER BY InvoiceNo").fetchall()
    assert ("Product A", 3.0) in rows
    assert ("UNKNOWN", None) in rows
    assert any(r[1] is None for r in rows)
    assert sum(r[4] for r in cross_tab(conn)) == 3
    conn.close()
