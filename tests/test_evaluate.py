"""T4.1：golden dataset 评测框架测试。"""
from pathlib import Path

import src.evaluate as evaluate
import src.graph as graph


CASES_PATH = Path("tests/data/dev/eval_cases.jsonl")


def test_eval_cases_dataset_is_valid():
    cases = evaluate.load_eval_cases(CASES_PATH)

    assert len(cases) >= 10
    assert any(case["expected_answerable"] for case in cases)
    assert any(not case["expected_answerable"] for case in cases)
    assert all(case["expected_intent"] in evaluate.ALLOWED_INTENTS for case in cases)


def test_evaluate_all_with_real_graph():
    summary, results = evaluate.evaluate_all(
        CASES_PATH,
        runner=graph.run,
    )

    failed = [result for result in results if not result["passed"]]

    assert summary["total"] == len(results)
    assert summary["failed"] == 0, failed
    assert summary["pass_rate"] == 1.0


def test_evaluate_case_detects_intent_mismatch():
    case = {
        "id": "intent_mismatch",
        "question": "测试问题",
        "category": "unit",
        "expected_intent": "stats",
        "expected_answerable": True,
    }

    state = {
        "intent": "query",
        "answerable": True,
        "trace": [],
        "answer": "",
        "answer_verification": {},
    }

    result = evaluate.evaluate_state(case, state)

    assert result["passed"] is False
    assert result["checks"]["intent"] is False


def test_evaluate_case_detects_missing_required_node():
    case = {
        "id": "missing_node",
        "question": "测试问题",
        "category": "unit",
        "expected_intent": "query",
        "expected_answerable": True,
        "expected_nodes": ["execute"],
    }

    state = {
        "intent": "query",
        "answerable": True,
        "trace": [
            {"node": "classify", "detail": "intent=query"},
        ],
        "answer": "",
        "answer_verification": {},
    }

    result = evaluate.evaluate_state(case, state)

    assert result["passed"] is False
    assert result["checks"]["required_nodes"] is False


def test_evaluate_case_detects_answer_guard_failure():
    case = {
        "id": "answer_guard_failed",
        "question": "测试问题",
        "category": "unit",
        "expected_intent": "query",
        "expected_answerable": True,
        "expected_answer_verification_ok": True,
    }

    state = {
        "intent": "query",
        "answerable": True,
        "trace": [],
        "answer": "",
        "answer_verification": {"ok": False},
    }

    result = evaluate.evaluate_state(case, state)

    assert result["passed"] is False
    assert result["checks"]["answer_verification"] is False


def test_write_markdown_report(tmp_path):
    summary = {
        "total": 1,
        "passed": 1,
        "failed": 0,
        "pass_rate": 1.0,
        "by_category": {
            "normal": {
                "total": 1,
                "passed": 1,
            }
        },
    }

    results = [
        {
            "id": "case_1",
            "question": "测试问题",
            "category": "normal",
            "passed": True,
            "checks": {
                "intent": True,
                "answerable": True,
            },
            "facts": {
                "intent": "query",
                "row_count": 1,
                "nodes": ["classify", "plan"],
            },
            "error": "",
        }
    ]

    output_path = tmp_path / "nested" / "eval_report.md"
    written = evaluate.write_markdown_report(
        summary,
        results,
        output_path,
    )

    text = written.read_text(encoding="utf-8")

    assert written.exists()
    assert "# DataMind Agent 评测报告" in text
    assert "PASS case_1" in text
    assert "100.00%" in text
