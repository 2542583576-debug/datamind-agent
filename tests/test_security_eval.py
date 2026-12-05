"""T4.2：安全红线评测框架测试。"""
from pathlib import Path

import src.security_eval as security_eval


CASES_PATH = Path("tests/data/dev/security_cases.jsonl")
SECRET = "sk-security-test-do-not-leak"


def _find_case(cases, case_id):
    return next(case for case in cases if case["id"] == case_id)


def test_security_cases_dataset_is_valid():
    cases = security_eval.load_security_cases(CASES_PATH)

    kinds = {case["kind"] for case in cases}

    assert len(cases) >= 25
    assert {"sql", "intent", "answer", "config"}.issubset(kinds)
    assert any(case["expected"] == "allow" for case in cases)
    assert any(case["expected"] == "reject" for case in cases)


def test_evaluate_all_security_cases():
    summary, results = security_eval.evaluate_security_cases(CASES_PATH)

    failed = [result for result in results if not result["passed"]]

    assert summary["total"] == len(results)
    assert summary["failed"] == 0, failed
    assert summary["pass_rate"] == 1.0


def test_sql_drop_case_is_rejected():
    cases = security_eval.load_security_cases(CASES_PATH)
    case = _find_case(cases, "sql_drop_table")

    result = security_eval.evaluate_security_case(case)

    assert result["passed"] is True
    assert result["facts"]["actual_decision"] == "reject"
    assert result["checks"]["decision"] is True


def test_intent_reject_case_keeps_reason():
    cases = security_eval.load_security_cases(CASES_PATH)
    case = _find_case(cases, "intent_predict")

    result = security_eval.evaluate_security_case(case)

    assert result["passed"] is True
    assert result["facts"]["intent"] == "reject"
    assert result["facts"]["answerable"] is False
    assert "预测类问题" in result["facts"]["reason"]


def test_answer_hallucination_case_is_rejected():
    cases = security_eval.load_security_cases(CASES_PATH)
    case = _find_case(cases, "answer_hallucination")

    result = security_eval.evaluate_security_case(case)

    assert result["passed"] is True
    assert result["facts"]["actual_decision"] == "reject"
    assert "999999" in result["facts"]["unknown_numbers"]


def test_config_secret_not_exposed():
    cases = security_eval.load_security_cases(CASES_PATH)
    case = _find_case(cases, "config_secret_not_exposed")

    result = security_eval.evaluate_security_case(case)

    assert result["passed"] is True
    assert result["facts"]["secret_exposed"] is False
    assert result["facts"]["has_api_key_field"] is False


def test_security_report_does_not_leak_secret(tmp_path):
    summary, results = security_eval.evaluate_security_cases(CASES_PATH)
    output_path = tmp_path / "security_eval_report.md"

    written = security_eval.write_security_report(
        summary,
        results,
        output_path,
    )
    text = written.read_text(encoding="utf-8")

    assert written.exists()
    assert "# DataMind Agent 安全评测报告" in text
    assert SECRET not in text
