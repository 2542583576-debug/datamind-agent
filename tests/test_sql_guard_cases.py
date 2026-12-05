"""T2.5：数据驱动 SQL 安全测试。"""
import json
from pathlib import Path

import pytest

from src.exceptions import DataValidationError
from src.sql_guard import validate_select


MAX = 1000
CASES_PATH = Path(__file__).resolve().parent / "data" / "dev" / "sql_cases.jsonl"


def load_cases():
    cases = []
    with CASES_PATH.open("r", encoding="utf-8") as f:
        for line_no, line in enumerate(f, start=1):
            line = line.strip()
            if not line:
                continue

            case = json.loads(line)
            required = {"id", "sql", "expected"}
            missing = required - set(case)
            if missing:
                raise ValueError(f"{CASES_PATH}:{line_no} 缺少字段：{missing}")

            if case["expected"] not in {"allow", "reject"}:
                raise ValueError(f"{CASES_PATH}:{line_no} expected 只能是 allow/reject")

            cases.append(case)

    ids = [case["id"] for case in cases]
    if len(ids) != len(set(ids)):
        raise ValueError("sql_cases.jsonl 中存在重复 id")

    return cases


CASES = load_cases()


def test_cases_dataset_is_valid():
    assert len(CASES) > 0
    assert any(case["expected"] == "allow" for case in CASES)
    assert any(case["expected"] == "reject" for case in CASES)


@pytest.mark.parametrize("case", CASES, ids=[case["id"] for case in CASES])
def test_sql_case(case):
    sql = case["sql"]
    max_rows = int(case.get("max_rows", MAX))

    if case["expected"] == "allow":
        out = validate_select(sql, max_rows)

        assert isinstance(out, str)
        assert out.strip()
        assert "LIMIT" in out.upper()

        if "expected_limit" in case:
            assert f"LIMIT {case['expected_limit']}" in out.upper()

        forbidden = case.get("forbidden_text")
        if forbidden:
            assert forbidden.upper() not in out.upper()

    else:
        with pytest.raises(DataValidationError):
            validate_select(sql, max_rows)
