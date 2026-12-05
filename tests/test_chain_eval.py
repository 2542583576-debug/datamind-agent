"""链式多轮评测：evaluate_case 的 steps 字段按轮执行并聚合。"""
from pathlib import Path

import pytest

import src.evaluate as evaluate
import src.graph as graph

CASES_PATH = Path("tests/data/dev/eval_cases.jsonl")


def _chain_cases():
    return [
        case
        for case in evaluate.load_eval_cases(CASES_PATH)
        if case["category"] == "chain"
    ]


CASES = _chain_cases()


def test_chain_dataset_is_valid():
    assert len(CASES) >= 3
    assert all(len(case["steps"]) >= 2 for case in CASES)


@pytest.mark.parametrize("case", CASES, ids=[case["id"] for case in CASES])
def test_chain_case(case):
    result = evaluate.evaluate_case(case, graph.run)

    assert result["passed"] is True, result
    facts = result["facts"]["steps"]
    assert len(facts) == len(case["steps"])
    for item in facts:
        assert item["passed"] is True


def test_chain_case_fails_when_one_step_fails():
    case = {
        "id": "chain_one_fail",
        "question": "链式测试",
        "category": "unit",
        "expected_intent": "query",
        "expected_answerable": True,
        "steps": [
            {
                "question": "查询各国家销售额前5",
                "expected_intent": "query",
                "expected_answerable": True,
                "expected_rows": 5,
            },
            {
                "question": "查询各国家销售额前5",
                "expected_intent": "stats",  # 故意错误
                "expected_answerable": True,
                "expected_rows": 5,
            },
        ],
    }

    result = evaluate.evaluate_case(case, graph.run)

    assert result["passed"] is False
    assert result["checks"]["step_1_passed"] is True
    assert result["checks"]["step_2_passed"] is False


def test_loader_rejects_empty_steps(tmp_path):
    bad_case = {
        "id": "bad",
        "question": "x",
        "category": "unit",
        "expected_intent": "query",
        "expected_answerable": True,
        "steps": [],
    }
    path = tmp_path / "bad.jsonl"
    path.write_text(
        __import__("json").dumps(bad_case, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="steps 必须是非空列表"):
        evaluate.load_eval_cases(path)
