"""多步骤任务评测：plan 阶段步骤完整性与链路可追踪性。"""
from pathlib import Path

import pytest

import src.evaluate as evaluate
import src.graph as graph

CASES_PATH = Path("tests/data/dev/eval_cases.jsonl")


def _multistep_cases():
    return [
        case
        for case in evaluate.load_eval_cases(CASES_PATH)
        if case["category"] == "multistep"
    ]


CASES = _multistep_cases()


def test_multistep_dataset_is_valid():
    assert len(CASES) >= 5
    assert len({case["id"] for case in CASES}) == len(CASES)
    assert all(case.get("expected_plan_contains") for case in CASES)


def test_generalization_multistep_cases_are_present():
    ids = {case["id"] for case in CASES}
    assert {
        "ms_gen_goods_rank",
        "ms_gen_limit_highest",
        "ms_gen_monthly_stats",
        "ms_gen_count_stats",
    }.issubset(ids)


@pytest.mark.parametrize("case", CASES, ids=[case["id"] for case in CASES])
def test_multistep_case(case):
    state = graph.run(case["question"])

    result = evaluate.evaluate_state(case, state)

    assert result["passed"] is True, result
    for check_name in result["checks"]:
        if check_name.startswith("plan_contains:"):
            assert result["checks"][check_name] is True


def test_plan_contains_detects_missing_step():
    case = {
        "id": "missing_plan_step",
        "question": "测试问题",
        "category": "unit",
        "expected_intent": "query",
        "expected_answerable": True,
        "expected_plan_contains": ["AST 校验", "不存在的步骤"],
    }
    state = {
        "intent": "query",
        "answerable": True,
        "plan": ["生成工具 SQL", "AST 校验", "只读执行"],
        "trace": [],
        "answer": "",
        "answer_verification": {},
    }

    result = evaluate.evaluate_state(case, state)

    assert result["passed"] is False
    assert result["checks"]["plan_contains:AST 校验"] is True
    assert result["checks"]["plan_contains:不存在的步骤"] is False
