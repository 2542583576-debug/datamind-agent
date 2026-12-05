"""T4.3：项目总验收报告生成测试。"""
from pathlib import Path

from src.project_report import (
    build_project_report,
    collect_db_facts,
    parse_report_metrics,
    render_project_report,
)


def test_parse_report_metrics():
    text = """
# 测试报告

- 总用例：11
- 通过：11
- 失败：0
- 通过率：100.00%
"""

    metrics = parse_report_metrics(text)

    assert metrics["total"] == "11"
    assert metrics["passed"] == "11"
    assert metrics["failed"] == "0"
    assert metrics["pass_rate"] == "100.00%"


def test_render_project_report_contains_key_sections():
    report = render_project_report(
        eval_metrics={
            "total": "11",
            "passed": "11",
            "failed": "0",
            "pass_rate": "100.00%",
        },
        security_metrics={
            "total": "30",
            "passed": "30",
            "failed": "0",
            "pass_rate": "100.00%",
        },
        db_facts={
            "raw_count": "1,067,371",
            "row_count": "1,067,371",
            "transactions_type": "VIEW",
            "cancelled_count": "19,494",
            "return_count": "22,950",
            "invalid_price_count": "6,207",
            "missing_customer_count": "243,007",
        },
        pytest_summary="168 passed",
    )

    assert "# DataMind Agent 项目总验收报告" in report
    assert "## 2. 数据资产" in report
    assert "## 4. 评测证据" in report
    assert "## 5. 可写进简历的项目描述" in report
    assert "1,067,371" in report
    assert "168 passed" in report
    assert "classify" in report
    assert "verify_answer" in report


def test_build_project_report_writes_file(tmp_path):
    eval_report = tmp_path / "eval.md"
    security_report = tmp_path / "security.md"
    output = tmp_path / "acceptance.md"

    eval_report.write_text(
        "- 总用例：7\n- 通过：7\n- 失败：0\n- 通过率：100.00%\n",
        encoding="utf-8",
    )
    security_report.write_text(
        "- 总用例：9\n- 通过：9\n- 失败：0\n- 通过率：100.00%\n",
        encoding="utf-8",
    )

    written = build_project_report(
        eval_report_path=eval_report,
        security_report_path=security_report,
        db_path=Path("not_exists.duckdb"),
        output_path=output,
        pytest_summary="test passed",
    )

    text = written.read_text(encoding="utf-8")

    assert written.exists()
    assert "test passed" in text
    assert "7" in text
    assert "9" in text


def test_collect_db_facts_from_real_db():
    facts = collect_db_facts()

    assert facts["row_count"] == "1,067,371"
    assert facts["raw_count"] == "1,067,371"
    assert facts["transactions_type"] == "VIEW"
    assert facts["cancelled_count"] == "19,494"
    assert facts["return_count"] == "22,950"
    assert facts["invalid_price_count"] == "6,207"
    assert facts["missing_customer_count"] == "243,007"
