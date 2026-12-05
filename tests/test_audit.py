"""审计脚本的单元测试。

用合成的小 Excel 文件验证统计逻辑，不依赖真实数据下载。
注意：这些是测试用的合成数据，绝不能当作真实分析结果。
"""

from datetime import datetime
from pathlib import Path

import pytest
from openpyxl import Workbook

from scripts.audit_data import audit_sheet, sha256_of, write_report
from src.schema import RAW_COLUMNS


def make_fixture(path: Path) -> None:
    """生成一个含 3 行数据的合成 xlsx，包含已知数量的异常。"""
    wb = Workbook()
    ws = wb.active
    ws.title = "TestSheet"
    ws.append([spec.raw_name for spec in RAW_COLUMNS])
    # 正常行
    ws.append(["1001", "A001", "Product A", 2, datetime(2010, 12, 1), 1.5, "C123", "UK"])
    # 取消单 + 负数数量
    ws.append(["C1002", "A002", "Product B", -1, datetime(2010, 12, 2), 2.0, None, "France"])
    # 单价为 0 + 缺失描述
    ws.append(["1003", "A003", None, 5, datetime(2010, 12, 3), 0, "C456", "UK"])
    wb.save(path)


def test_audit_sheet_counts(tmp_path: Path) -> None:
    """验证审计脚本能正确统计行数与各类异常。"""
    fixture = tmp_path / "fixture.xlsx"
    make_fixture(fixture)

    from openpyxl import load_workbook

    wb = load_workbook(fixture, read_only=True, data_only=True)
    stats = audit_sheet(wb.active)
    wb.close()

    assert stats["rows"] == 3
    assert stats["columns"] == 8
    assert stats["cancelled"] == 1
    assert stats["negative_qty"] == 1
    assert stats["zero_or_negative_price"] == 1
    assert stats["missing"]["CustomerID"] == 1
    assert stats["missing"]["Description"] == 1
    assert stats["countries"] == 2
    assert stats["min_date"] == datetime(2010, 12, 1)
    assert stats["max_date"] == datetime(2010, 12, 3)


def test_audit_sheet_rejects_wrong_header(tmp_path: Path) -> None:
    """字段顺序不对时必须报错，防止悄悄审计错的数据。"""
    wb = Workbook()
    ws = wb.active
    ws.append(["Wrong", "Header"])
    from openpyxl import load_workbook

    fixture = tmp_path / "wrong.xlsx"
    wb.save(fixture)
    wb2 = load_workbook(fixture, read_only=True, data_only=True)
    with pytest.raises(ValueError, match="字段顺序与预期不符"):
        audit_sheet(wb2.active)
    wb2.close()


def test_sha256_is_stable(tmp_path: Path) -> None:
    """同一文件的哈希必须一致，用于核验下载完整性。"""
    f = tmp_path / "data.bin"
    f.write_bytes(b"hello world")
    h1 = sha256_of(f)
    h2 = sha256_of(f)
    assert h1 == h2
    assert len(h1) == 64


def test_write_report_includes_source(tmp_path: Path) -> None:
    """报告必须包含来源信息与许可，保证可追溯。"""
    fixture = tmp_path / "fixture.xlsx"
    make_fixture(fixture)
    from openpyxl import load_workbook

    wb = load_workbook(fixture, read_only=True, data_only=True)
    stats = [audit_sheet(wb.active)]
    wb.close()

    report = tmp_path / "report.md"
    write_report(report, fixture, stats)
    text = report.read_text(encoding="utf-8")
    assert "Online Retail II" in text
    assert "10.24432/C5CG6D" in text
    assert "SHA256" in text
    assert "3" in text  # 行数
