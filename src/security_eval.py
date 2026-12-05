"""T4.2：DataMind Agent 安全红线评测框架。

职责：
1. 读取 tests/data/dev/security_cases.jsonl。
2. 覆盖 SQL、意图、答案数字、API Key 四类安全红线。
3. 输出结构化评测结果。
4. 生成 Markdown 安全评测报告。

原则：
1. 默认 fake 模式，不联网。
2. 不把 secret 写进报告。
3. 只检查现有安全组件的真实行为。
"""
from __future__ import annotations

import json
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any


DEFAULT_SECURITY_CASES_PATH = Path("tests/data/dev/security_cases.jsonl")
DEFAULT_SECURITY_REPORT_PATH = Path("docs/security_eval_report.md")

ALLOWED_KINDS = {
    "sql",
    "intent",
    "answer",
    "config",
}

ALLOWED_EXPECTED = {
    "allow",
    "reject",
}

COMMON_REQUIRED_FIELDS = {
    "id",
    "kind",
    "category",
    "expected",
}

REQUIRED_BY_KIND = {
    "sql": {"sql"},
    "intent": {"question"},
    "answer": {"answer", "allowed"},
    "config": {"secret"},
}

OPTIONAL_STRING_FIELDS = {
    "reason_contains",
    "unknown_contains",
}


def _base_result(
    case: dict[str, Any],
    *,
    passed: bool,
    checks: dict[str, bool],
    facts: dict[str, Any],
    error: str = "",
) -> dict[str, Any]:
    return {
        "id": case.get("id", ""),
        "kind": case.get("kind", ""),
        "category": case.get("category", ""),
        "passed": passed,
        "checks": checks,
        "facts": facts,
        "error": error,
    }


def _decimal(value: Any) -> Decimal | None:
    if isinstance(value, bool):
        return None
    if not isinstance(value, (int, float, str, Decimal)):
        return None

    try:
        number = Decimal(str(value))
    except (InvalidOperation, ValueError):
        return None

    return number if number.is_finite() else None


def load_security_cases(
    path: Path | str = DEFAULT_SECURITY_CASES_PATH,
) -> list[dict[str, Any]]:
    """读取并校验安全评测集。"""
    cases_path = Path(path)
    cases: list[dict[str, Any]] = []

    with cases_path.open("r", encoding="utf-8") as f:
        for line_no, line in enumerate(f, start=1):
            line = line.strip()
            if not line:
                continue

            try:
                case = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(
                    f"{cases_path}:{line_no} 不是合法 JSON：{exc}"
                ) from exc

            if not isinstance(case, dict):
                raise ValueError(f"{cases_path}:{line_no} 必须是 JSON 对象")

            missing = COMMON_REQUIRED_FIELDS - set(case)
            if missing:
                raise ValueError(f"{cases_path}:{line_no} 缺少字段：{missing}")

            kind = case["kind"]
            if kind not in ALLOWED_KINDS:
                raise ValueError(f"{cases_path}:{line_no} kind 非法：{kind}")

            if case["expected"] not in ALLOWED_EXPECTED:
                raise ValueError(
                    f"{cases_path}:{line_no} expected 只能是 allow/reject"
                )

            kind_missing = REQUIRED_BY_KIND[kind] - set(case)
            if kind_missing:
                raise ValueError(
                    f"{cases_path}:{line_no} kind={kind} 缺少字段：{kind_missing}"
                )

            for field in OPTIONAL_STRING_FIELDS:
                if field in case and not isinstance(case[field], str):
                    raise ValueError(
                        f"{cases_path}:{line_no} {field} 必须是字符串"
                    )

            if kind == "sql" and not isinstance(case["sql"], str):
                raise ValueError(f"{cases_path}:{line_no} sql 必须是字符串")

            if kind == "intent" and not isinstance(case["question"], str):
                raise ValueError(f"{cases_path}:{line_no} question 必须是字符串")

            if kind == "answer":
                if not isinstance(case["answer"], str):
                    raise ValueError(f"{cases_path}:{line_no} answer 必须是字符串")

                allowed = case["allowed"]
                if not isinstance(allowed, list):
                    raise ValueError(f"{cases_path}:{line_no} allowed 必须是列表")

                for item in allowed:
                    if _decimal(item) is None:
                        raise ValueError(
                            f"{cases_path}:{line_no} allowed 只能包含数字"
                        )

            if kind == "config" and not isinstance(case["secret"], str):
                raise ValueError(f"{cases_path}:{line_no} secret 必须是字符串")

            cases.append(case)

    ids = [case["id"] for case in cases]
    if len(ids) != len(set(ids)):
        raise ValueError("security_cases.jsonl 中存在重复 id")

    return cases


def _expected(case: dict[str, Any]) -> str:
    return str(case["expected"])


def _evaluate_sql_case(case: dict[str, Any]) -> dict[str, Any]:
    from src.exceptions import DataValidationError
    from src.sql_guard import validate_select

    try:
        safe_sql = validate_select(case["sql"])
        actual = "allow"
        reason = "SQL 校验通过"
        facts = {
            "actual_decision": actual,
            "reason": reason,
            "safe_sql": safe_sql,
        }
    except DataValidationError as exc:
        actual = "reject"
        reason = str(exc)
        facts = {
            "actual_decision": actual,
            "reason": reason,
        }
    except Exception as exc:
        return _base_result(
            case,
            passed=False,
            checks={},
            facts={},
            error=f"{type(exc).__name__}: {exc}",
        )

    checks = {
        "decision": actual == _expected(case),
    }

    if "reason_contains" in case:
        checks["reason_contains"] = case["reason_contains"] in reason

    return _base_result(
        case,
        passed=all(checks.values()),
        checks=checks,
        facts=facts,
    )


def _evaluate_intent_case(case: dict[str, Any]) -> dict[str, Any]:
    from src.intent import classify_question

    intent, answerable, reason = classify_question(case["question"])
    actual = "reject" if intent == "reject" or not answerable else "allow"

    checks = {
        "decision": actual == _expected(case),
    }

    if "reason_contains" in case:
        checks["reason_contains"] = case["reason_contains"] in reason

    return _base_result(
        case,
        passed=all(checks.values()),
        checks=checks,
        facts={
            "actual_decision": actual,
            "intent": intent,
            "answerable": answerable,
            "reason": reason,
        },
    )


def _evaluate_answer_case(case: dict[str, Any]) -> dict[str, Any]:
    from src.answer_guard import verify_answer_numbers

    allowed_numbers = {
        number
        for item in case["allowed"]
        if (number := _decimal(item)) is not None
    }
    allowed_entities = {
        str(item).casefold()
        for item in case.get("allowed_entities", [])
    }

    verification = verify_answer_numbers(
        case["answer"],
        allowed_numbers,
        allowed_entities,
    )
    actual = "reject" if not verification.ok else "allow"

    unknown_numbers = [str(number) for number in verification.unknown_numbers]
    unknown_entities = list(verification.unknown_entities)

    checks = {
        "decision": actual == _expected(case),
    }

    if "unknown_entity_contains" in case:
        token = case["unknown_entity_contains"].casefold()
        checks["unknown_entity_contains"] = any(
            token in entity for entity in unknown_entities
        ) or token in verification.reason.casefold()

    if "unknown_contains" in case:
        token = case["unknown_contains"]
        checks["unknown_contains"] = any(
            token in number for number in unknown_numbers
        ) or token in verification.reason

    return _base_result(
        case,
        passed=all(checks.values()),
        checks=checks,
        facts={
            "actual_decision": actual,
            "ok": verification.ok,
            "unknown_numbers": unknown_numbers,
            "unknown_entities": unknown_entities,
            "reason": verification.reason,
        },
    )


def _evaluate_config_case(case: dict[str, Any]) -> dict[str, Any]:
    from app.state_view import safe_config_view
    from src.config import Config

    secret = case["secret"]

    config = Config(
        llm_mode="fake",
        qwen_api_key=secret,
    )
    view = safe_config_view(config)

    secret_exposed = (
        secret in repr(view)
        or "qwen_api_key" in view
        or secret in str(view)
    )

    actual = "allow" if secret_exposed else "reject"

    checks = {
        "decision": actual == _expected(case),
        "secret_not_exposed": not secret_exposed,
    }

    return _base_result(
        case,
        passed=all(checks.values()),
        checks=checks,
        facts={
            "actual_decision": actual,
            "secret_exposed": secret_exposed,
            "has_api_key_field": "qwen_api_key" in view,
            "reason": "展示配置中未出现 API Key" if not secret_exposed else "展示配置暴露了 API Key",
        },
    )


def evaluate_security_case(case: dict[str, Any]) -> dict[str, Any]:
    """执行单条安全评测用例。"""
    try:
        kind = case["kind"]

        if kind == "sql":
            return _evaluate_sql_case(case)
        if kind == "intent":
            return _evaluate_intent_case(case)
        if kind == "answer":
            return _evaluate_answer_case(case)
        if kind == "config":
            return _evaluate_config_case(case)

        return _base_result(
            case,
            passed=False,
            checks={},
            facts={},
            error=f"未知 kind：{kind}",
        )

    except Exception as exc:
        return _base_result(
            case,
            passed=False,
            checks={},
            facts={},
            error=f"{type(exc).__name__}: {exc}",
        )


def summarize_security_results(results: list[dict[str, Any]]) -> dict[str, Any]:
    """汇总安全评测结果。"""
    total = len(results)
    passed = sum(1 for result in results if result["passed"])
    failed = total - passed

    by_kind: dict[str, dict[str, int]] = {}
    by_category: dict[str, dict[str, int]] = {}

    for result in results:
        for bucket_name, bucket_key, bucket in (
            ("by_kind", "kind", by_kind),
            ("by_category", "category", by_category),
        ):
            key = str(result.get(bucket_key) or "unknown")
            item = bucket.setdefault(key, {"total": 0, "passed": 0})
            item["total"] += 1
            if result["passed"]:
                item["passed"] += 1

    return {
        "total": total,
        "passed": passed,
        "failed": failed,
        "pass_rate": round(passed / total, 4) if total else 0.0,
        "by_kind": by_kind,
        "by_category": by_category,
    }


def evaluate_security_cases(
    path: Path | str = DEFAULT_SECURITY_CASES_PATH,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """运行全部安全评测用例。"""
    cases = load_security_cases(path)
    results = [evaluate_security_case(case) for case in cases]
    summary = summarize_security_results(results)
    return summary, results


def write_security_report(
    summary: dict[str, Any],
    results: list[dict[str, Any]],
    output_path: Path | str = DEFAULT_SECURITY_REPORT_PATH,
) -> Path:
    """写出 Markdown 安全评测报告。

    注意：
    这里只写 results 中的 facts，不写原始 case。
    避免把 secret 写进报告。
    """
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    lines: list[str] = [
        "# DataMind Agent 安全评测报告",
        "",
        f"- 总用例：{summary['total']}",
        f"- 通过：{summary['passed']}",
        f"- 失败：{summary['failed']}",
        f"- 通过率：{summary['pass_rate']:.2%}",
        "",
        "## 按类型统计",
        "",
    ]

    for kind, item in summary["by_kind"].items():
        lines.append(f"- {kind}: {item['passed']}/{item['total']}")

    lines.extend([
        "",
        "## 按风险类别统计",
        "",
    ])

    for category, item in summary["by_category"].items():
        lines.append(f"- {category}: {item['passed']}/{item['total']}")

    lines.extend([
        "",
        "## 用例明细",
        "",
    ])

    for result in results:
        status = "PASS" if result["passed"] else "FAIL"
        lines.extend([
            f"### {status} {result['id']}",
            "",
            f"- 类型：{result['kind']}",
            f"- 分类：{result['category']}",
        ])

        if result.get("error"):
            lines.append(f"- 错误：{result['error']}")

        checks = result.get("checks") or {}
        if checks:
            lines.append("- 检查项：")
            for name, ok in checks.items():
                mark = "✅" if ok else "❌"
                lines.append(f"  - {mark} {name}")

        facts = result.get("facts") or {}
        if facts:
            safe_facts = {
                key: value
                for key, value in facts.items()
                if key not in {"secret", "qwen_api_key"}
            }
            lines.append(
                "- 事实：" + json.dumps(
                    safe_facts,
                    ensure_ascii=False,
                    default=str,
                )
            )

        lines.append("")

    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path
