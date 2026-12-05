"""P1：泛化评测——同一意图换多种问法仍能正确识别、选工具、走完链路。"""
from pathlib import Path

import pytest

import src.evaluate as evaluate
import src.graph as graph

CASES_PATH = Path("tests/data/dev/eval_cases.jsonl")


def _generalization_cases():
    return [
        case
        for case in evaluate.load_eval_cases(CASES_PATH)
        if case["category"] == "generalization"
    ]


CASES = _generalization_cases()


def test_generalization_dataset_is_valid():
    assert len(CASES) >= 25

    intents = {case["expected_intent"] for case in CASES}
    assert {"query", "stats", "chart", "anomaly", "reject"}.issubset(intents)

    ids = [case["id"] for case in CASES]
    assert len(ids) == len(set(ids))


@pytest.mark.parametrize("case", CASES, ids=[case["id"] for case in CASES])
def test_generalization_case(case):
    state = graph.run(case["question"])

    assert state["intent"] == case["expected_intent"]
    assert bool(state.get("answerable", False)) == case["expected_answerable"]
    assert state.get("selected_tool", "") == case.get("expected_tool", "")

    nodes = [item["node"] for item in state["trace"]]

    for node in case.get("expected_nodes", []):
        assert node in nodes

    for node in case.get("forbidden_nodes", []):
        assert node not in nodes

    if "expected_sql_validation_ok" in case:
        validation = state.get("sql_validation") or {}
        assert bool(validation.get("ok", False)) is case["expected_sql_validation_ok"]

    if "expected_answer_verification_ok" in case:
        verification = state.get("answer_verification") or {}
        assert bool(verification.get("ok", False)) is case["expected_answer_verification_ok"]

    query_result = state.get("query_result")
    rows = (
        query_result.get("row_count", 0)
        if isinstance(query_result, dict)
        else 0
    )

    if "expected_rows" in case:
        assert rows == case["expected_rows"]

    if "expected_min_rows" in case:
        assert rows >= case["expected_min_rows"]

    if "expected_max_rows" in case:
        assert rows <= case["expected_max_rows"]

    if case.get("expected_reject"):
        assert "抱歉" in state["answer"]
        assert case["reason_contains"] in state["reject_reason"]


def test_eval_report_includes_generalization_category():
    summary, results = evaluate.evaluate_all(CASES_PATH)

    bucket = summary["by_category"]["generalization"]

    assert bucket["total"] == len(CASES)
    assert bucket["passed"] == bucket["total"]
    assert all(result["passed"] for result in results if result["category"] == "generalization")
