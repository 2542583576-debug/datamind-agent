"""T4.1：DataMind Agent 离线评测框架。

职责：
1. 读取 tests/data/dev/eval_cases.jsonl。
2. 逐条调用 Agent。
3. 检查意图、拒答、节点路径、SQL 校验、数字校验、返回行数。
4. 汇总通过率。
5. 生成 Markdown 评测报告。

原则：
1. 默认 fake 模式，不联网。
2. 评测代码不重新计算业务数字。
3. 只检查 graph.run() 返回的 state。
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Callable


DEFAULT_CASES_PATH = Path("tests/data/dev/eval_cases.jsonl")
DEFAULT_REPORT_PATH = Path("docs/eval_report.md")

ALLOWED_INTENTS = {
    "query",
    "stats",
    "anomaly",
    "chart",
    "reject",
}

_REQUIRED_FIELDS = {
    "id",
    "question",
    "category",
    "expected_intent",
    "expected_answerable",
}

_BOOL_FIELDS = {
    "expected_answerable",
    "expected_sql_validation_ok",
    "expected_answer_verification_ok",
    "expected_reject",
}

_INT_FIELDS = {
    "expected_rows",
    "expected_min_rows",
    "expected_max_rows",
}

_LIST_FIELDS = {
    "expected_nodes",
    "forbidden_nodes",
    "expected_plan_contains",
}

_STRING_FIELDS = {
    "reason_contains",
    "answer_contains",
}


def _as_int(value: Any, default: int = 0) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def load_eval_cases(path: Path | str = DEFAULT_CASES_PATH) -> list[dict[str, Any]]:
    """读取并校验评测集。"""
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
                raise ValueError(f"{cases_path}:{line_no} 不是合法 JSON：{exc}") from exc

            if not isinstance(case, dict):
                raise ValueError(f"{cases_path}:{line_no} 必须是 JSON 对象")

            missing = _REQUIRED_FIELDS - set(case)
            if missing:
                raise ValueError(f"{cases_path}:{line_no} 缺少字段：{missing}")

            if case["expected_intent"] not in ALLOWED_INTENTS:
                raise ValueError(
                    f"{cases_path}:{line_no} expected_intent 非法：{case['expected_intent']}"
                )

            for field in _BOOL_FIELDS:
                if field in case and not isinstance(case[field], bool):
                    raise ValueError(f"{cases_path}:{line_no} {field} 必须是 bool")

            for field in _INT_FIELDS:
                if field in case:
                    value = case[field]
                    if not isinstance(value, int) or isinstance(value, bool):
                        raise ValueError(f"{cases_path}:{line_no} {field} 必须是整数")

            for field in _LIST_FIELDS:
                if field in case:
                    value = case[field]
                    if not isinstance(value, list) or not all(
                        isinstance(item, str) for item in value
                    ):
                        raise ValueError(
                            f"{cases_path}:{line_no} {field} 必须是字符串列表"
                        )

            for field in _STRING_FIELDS:
                if field in case and not isinstance(case[field], str):
                    raise ValueError(f"{cases_path}:{line_no} {field} 必须是字符串")

            if "steps" in case:
                steps = case["steps"]
                if not isinstance(steps, list) or not steps:
                    raise ValueError(f"{cases_path}:{line_no} steps 必须是非空列表")
                for step_index, step in enumerate(steps, start=1):
                    if not isinstance(step, dict):
                        raise ValueError(
                            f"{cases_path}:{line_no} steps[{step_index}] 必须是对象"
                        )
                    if not isinstance(step.get("question"), str) or not step["question"].strip():
                        raise ValueError(
                            f"{cases_path}:{line_no} steps[{step_index}] 缺少 question"
                        )
                    for field in _BOOL_FIELDS | _INT_FIELDS:
                        if field in step and not isinstance(step[field], int if field in _INT_FIELDS else bool):
                            raise ValueError(
                                f"{cases_path}:{line_no} steps[{step_index}].{field} 类型错误"
                            )

            cases.append(case)

    ids = [case["id"] for case in cases]
    if len(ids) != len(set(ids)):
        raise ValueError("eval_cases.jsonl 中存在重复 id")

    return cases


def trace_nodes_from_state(state: dict[str, Any]) -> list[str]:
    """从 state.trace 中抽取节点路径。"""
    trace = state.get("trace", [])
    if not isinstance(trace, list):
        return []

    nodes: list[str] = []
    for item in trace:
        if isinstance(item, dict) and item.get("node"):
            nodes.append(str(item["node"]))

    return nodes


def evaluate_state(case: dict[str, Any], state: dict[str, Any]) -> dict[str, Any]:
    """用一条评测用例检查一个 state。"""
    checks: dict[str, bool] = {}

    nodes = trace_nodes_from_state(state)

    checks["intent"] = state.get("intent") == case["expected_intent"]
    checks["answerable"] = bool(state.get("answerable", False)) == case[
        "expected_answerable"
    ]

    required_nodes = case.get("expected_nodes", [])
    checks["required_nodes"] = all(node in nodes for node in required_nodes)

    forbidden_nodes = case.get("forbidden_nodes", [])
    checks["forbidden_nodes"] = all(node not in nodes for node in forbidden_nodes)

    plan_text = " ".join(str(item) for item in (state.get("plan") or []))
    for step in case.get("expected_plan_contains", []):
        checks[f"plan_contains:{step}"] = step in plan_text

    if "expected_reject" in case:
        has_reject = "reject" in nodes
        checks["reject_node"] = has_reject == bool(case["expected_reject"])

    if "expected_sql_validation_ok" in case:
        validation = state.get("sql_validation") or {}
        if not isinstance(validation, dict):
            validation = {}

        actual = bool(validation.get("ok", False))
        checks["sql_validation"] = actual == bool(case["expected_sql_validation_ok"])

    if "expected_answer_verification_ok" in case:
        verification = state.get("answer_verification") or {}
        if not isinstance(verification, dict):
            verification = {}

        actual = bool(verification.get("ok", False))
        checks["answer_verification"] = actual == bool(
            case["expected_answer_verification_ok"]
        )

    query_result = state.get("query_result")
    if isinstance(query_result, dict):
        actual_rows = _as_int(query_result.get("row_count", 0))
    else:
        actual_rows = 0

    if "expected_rows" in case:
        checks["rows"] = actual_rows == case["expected_rows"]

    if "expected_min_rows" in case:
        checks["min_rows"] = actual_rows >= case["expected_min_rows"]

    if "expected_max_rows" in case:
        checks["max_rows"] = actual_rows <= case["expected_max_rows"]

    answer = state.get("answer")
    if not isinstance(answer, str):
        answer = str(answer or "")

    if "answer_contains" in case:
        checks["answer_contains"] = case["answer_contains"] in answer

    reject_reason = state.get("reject_reason")
    if not isinstance(reject_reason, str):
        reject_reason = str(reject_reason or "")

    if "reason_contains" in case:
        checks["reason_contains"] = case["reason_contains"] in reject_reason

    checks["no_error"] = not bool(state.get("error"))

    passed = all(checks.values())

    return {
        "id": case["id"],
        "question": case["question"],
        "category": case["category"],
        "passed": passed,
        "checks": checks,
        "facts": {
            "intent": state.get("intent"),
            "answerable": state.get("answerable"),
            "row_count": actual_rows,
            "nodes": nodes,
        },
        "error": "",
    }


def evaluate_case(
    case: dict[str, Any],
    runner: Callable[[str], dict[str, Any]],
) -> dict[str, Any]:
    """执行单条评测用例；含 steps 时按多轮链式执行并聚合。"""
    steps = case.get("steps")
    if steps:
        return _evaluate_chain_case(case, runner, steps)

    try:
        state = runner(case["question"])
    except Exception as exc:
        return {
            "id": case.get("id", ""),
            "question": case.get("question", ""),
            "category": case.get("category", ""),
            "passed": False,
            "checks": {},
            "facts": {},
            "error": f"{type(exc).__name__}: {exc}",
        }

    return evaluate_state(case, state)


def _evaluate_chain_case(
    case: dict[str, Any],
    runner: Callable[[str], dict[str, Any]],
    steps: list[dict[str, Any]],
) -> dict[str, Any]:
    """多轮链式用例：每轮独立检查，全部通过才算通过。"""
    checks: dict[str, bool] = {}
    step_results: list[dict[str, Any]] = []
    error = ""

    for index, step in enumerate(steps, start=1):
        sub_case = {**case, **step}
        sub_case["question"] = step.get("question", "")
        try:
            state = runner(sub_case["question"])
        except Exception as exc:
            checks[f"step_{index}_error"] = False
            error = f"step_{index}: {type(exc).__name__}: {exc}"
            step_results.append({
                "step": index,
                "question": sub_case["question"],
                "passed": False,
                "checks": {},
            })
            continue

        result = evaluate_state(sub_case, state)
        checks[f"step_{index}_passed"] = result["passed"]
        for name, ok in result["checks"].items():
            checks[f"step_{index}_{name}"] = ok
        step_results.append({
            "step": index,
            "question": sub_case["question"],
            "passed": result["passed"],
            "checks": result["checks"],
            "facts": result["facts"],
        })

    passed = bool(checks) and all(checks.values())

    return {
        "id": case.get("id", ""),
        "question": case.get("question", ""),
        "category": case.get("category", ""),
        "passed": passed,
        "checks": checks,
        "facts": {"steps": step_results},
        "error": error,
    }


def summarize_results(results: list[dict[str, Any]]) -> dict[str, Any]:
    """汇总评测结果。"""
    total = len(results)
    passed = sum(1 for result in results if result["passed"])
    failed = total - passed

    by_category: dict[str, dict[str, int]] = {}
    for result in results:
        category = str(result.get("category") or "unknown")
        bucket = by_category.setdefault(category, {"total": 0, "passed": 0})
        bucket["total"] += 1
        if result["passed"]:
            bucket["passed"] += 1

    return {
        "total": total,
        "passed": passed,
        "failed": failed,
        "pass_rate": round(passed / total, 4) if total else 0.0,
        "by_category": by_category,
    }


def evaluate_all(
    cases_path: Path | str = DEFAULT_CASES_PATH,
    runner: Callable[[str], dict[str, Any]] | None = None,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """运行全部评测用例。"""
    cases = load_eval_cases(cases_path)

    if runner is None:
        from src.graph import run as runner

    results = [evaluate_case(case, runner) for case in cases]
    summary = summarize_results(results)

    return summary, results


def write_markdown_report(
    summary: dict[str, Any],
    results: list[dict[str, Any]],
    output_path: Path | str = DEFAULT_REPORT_PATH,
) -> Path:
    """写出 Markdown 评测报告。"""
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    lines: list[str] = [
        "# DataMind Agent 评测报告",
        "",
        f"- 总用例：{summary['total']}",
        f"- 通过：{summary['passed']}",
        f"- 失败：{summary['failed']}",
        f"- 通过率：{summary['pass_rate']:.2%}",
        "",
        "## 分类结果",
        "",
    ]

    for category, item in summary["by_category"].items():
        lines.append(
            f"- {category}: {item['passed']}/{item['total']}"
        )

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
            f"- 问题：{result['question']}",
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
            lines.append(
                f"- 实际意图：{facts.get('intent')}；"
                f"实际行数：{facts.get('row_count')}；"
                f"节点路径：{' → '.join(facts.get('nodes', []))}"
            )

        lines.append("")

    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path
