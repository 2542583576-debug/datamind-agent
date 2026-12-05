"""T3.3：SQL 校验失败有限重试测试。"""
import json
from pathlib import Path

import pytest

import src.graph as graph
from src.sql_guard import validate_select
from src.sql_retry import  repair_sql


CASES_PATH = Path(__file__).resolve().parent / "data" / "dev" / "sql_retry_cases.jsonl"


def load_cases():
    cases = []

    with CASES_PATH.open("r", encoding="utf-8") as f:
        for line_no, line in enumerate(f, start=1):
            line = line.strip()
            if not line:
                continue

            case = json.loads(line)

            required = {"id", "intent", "bad_sql", "expected"}
            missing = required - set(case)
            if missing:
                raise ValueError(f"{CASES_PATH}:{line_no} 缺少字段：{missing}")

            if case["expected"] not in {"repair", "reject"}:
                raise ValueError(f"{CASES_PATH}:{line_no} expected 只能是 repair/reject")

            cases.append(case)

    ids = [case["id"] for case in cases]
    if len(ids) != len(set(ids)):
        raise ValueError("sql_retry_cases.jsonl 中存在重复 id")

    return cases


CASES = load_cases()


def test_sql_retry_cases_dataset_is_valid():
    assert len(CASES) > 0
    assert any(case["expected"] == "repair" for case in CASES)
    assert any(case["expected"] == "reject" for case in CASES)


@pytest.mark.parametrize("case", CASES, ids=[case["id"] for case in CASES])
def test_repair_case(case):
    decision = repair_sql(
        bad_sql=case["bad_sql"],
        validation_reason="测试失败",
        intent=case["intent"],
    )

    if case["expected"] == "repair":
        assert decision.can_retry is True
        assert decision.repaired_sql
        validate_select(decision.repaired_sql)
    else:
        assert decision.can_retry is False
        assert decision.repaired_sql == ""
        if "reason_contains" in case:
            assert case["reason_contains"] in decision.reason




def test_graph_recovers_from_select_star(monkeypatch):
    monkeypatch.setattr(
        graph,
        "generate_sql",
        lambda intent, question: "SELECT * FROM transactions LIMIT 5",
    )

    state = graph.run("查询交易数据")

    assert state["sql_validation"]["ok"] is True
    assert state["query_result"]["row_count"] == 5
    assert state["retry_count"] == 1
    assert state["answer"]

    nodes = [item["node"] for item in state["trace"]]
    assert "retry_sql" in nodes
    assert nodes.count("validate_sql") == 2
    assert "execute" in nodes
    assert "reject" not in nodes


def test_graph_rejects_after_nonrepairable_sql(monkeypatch):
    monkeypatch.setattr(
        graph,
        "generate_sql",
        lambda intent, question: "DROP TABLE transactions",
    )

    state = graph.run("查询交易数据")

    assert state["sql_validation"]["ok"] is False
    assert state["retry_count"] == 1
    assert state.get("query_result") is None
    assert "不可恢复" in state["reject_reason"]

    nodes = [item["node"] for item in state["trace"]]
    assert "retry_sql" in nodes
    assert "execute" not in nodes
    assert "reject" in nodes

    def test_repair_does_not_use_generic_template():
        decision = repair_sql(
            bad_sql="SELECT NonExistColumn FROM transactions",
            validation_reason="测试失败",
            intent="query",
            question="查各国家销售额",
        )

        assert decision.can_retry is False
        assert decision.repaired_sql == ""
        assert "拒绝改用模板" in decision.reason
