"""T3.6：Streamlit 展示层辅助函数。

设计原则：
1. 本模块不依赖 streamlit，方便离线测试。
2. 只读取 state，不重新计算数字。
3. 图表 spec 仍然由 src.chart_spec 生成。
4. 不展示 API Key。
"""
from __future__ import annotations

from typing import Any

from src.chart_spec import bar_spec_from_result, line_spec_from_result
from src.config import Config
from src.exceptions import DataValidationError


def _as_int(value: Any, default: int = 0) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def get_query_result(state: dict[str, Any]) -> dict[str, Any] | None:
    """安全读取 query_result。"""
    result = state.get("query_result")
    if not isinstance(result, dict):
        return None

    columns = result.get("columns")
    rows = result.get("rows")

    if not isinstance(columns, list) or not isinstance(rows, list):
        return None

    return {
        "columns": columns,
        "rows": rows,
        "row_count": _as_int(result.get("row_count", len(rows))),
    }


def answer_text(state: dict[str, Any]) -> str:
    """取得最终回答文本。"""
    answer = state.get("answer")
    if isinstance(answer, str) and answer.strip():
        return answer
    return "暂无回答。"


def trace_nodes(state: dict[str, Any]) -> list[str]:
    """取得 trace 里的节点路径。"""
    trace = state.get("trace", [])
    if not isinstance(trace, list):
        return []

    nodes: list[str] = []
    for item in trace:
        if isinstance(item, dict) and item.get("node"):
            nodes.append(str(item["node"]))

    return nodes


def result_table(state: dict[str, Any]) -> dict[str, Any]:
    """取得可展示的查询结果表。"""
    result = get_query_result(state)
    if result is None:
        return {
            "columns": [],
            "rows": [],
            "row_count": 0,
        }
    return result


def summary_metrics(state: dict[str, Any]) -> dict[str, Any]:
    """取得页面顶部指标。"""
    result = get_query_result(state)

    verification = state.get("answer_verification")
    if not isinstance(verification, dict):
        verification = {}

    reject_reason = state.get("reject_reason", "")
    if not isinstance(reject_reason, str):
        reject_reason = str(reject_reason)

    return {
        "intent": str(state.get("intent") or "-"),
        "answerable": bool(state.get("answerable", False)),
        "row_count": result["row_count"] if result else 0,
        "answer_ok": bool(verification.get("ok", False)),
        "reject_reason": reject_reason,
    }


def sql_view(state: dict[str, Any]) -> dict[str, Any]:
    """取得 SQL 生成、校验、重试 information。"""
    validation = state.get("sql_validation") or {}
    if not isinstance(validation, dict):
        validation = {}

    retry_history = state.get("retry_history") or []
    if not isinstance(retry_history, list):
        retry_history = []

    return {
        "sql": str(state.get("sql") or ""),
        "safe_sql": str(state.get("safe_sql") or ""),
        "validation": validation,
        "retry_count": _as_int(state.get("retry_count", 0)),
        "retry_history": retry_history,
    }


def build_chart_spec_from_state(
    state: dict[str, Any],
    *,
    x: str,
    y: str,
    chart_type: str = "bar",
    limit: int = 1000,
) -> dict[str, Any] | None:
    """从确定性查询结果生成图表 spec。

    注意：
    这里不计算数字，只把 query_result 交给 chart_spec。
    """
    result = get_query_result(state)
    if result is None:
        return None

    normalized = str(chart_type).strip().lower()

    if normalized == "bar":
        builder = bar_spec_from_result
    elif normalized == "line":
        builder = line_spec_from_result
    else:
        raise DataValidationError(
            f"不支持的图表类型：{chart_type!r}；只允许 bar / line"
        )

    return builder(
        result,
        x=x,
        y=y,
        limit=limit,
    )


def safe_config_view(config: Config) -> dict[str, Any]:
    """生成可安全展示的配置视图。

    明确排除 qwen_api_key。
    """
    return {
        "llm_mode": config.llm_mode,
        "qwen_model": config.qwen_model,
        "qwen_base_url": config.qwen_base_url,
        "db_path": str(config.db_path),
        "max_query_rows": config.max_query_rows,
        "query_timeout_sec": config.query_timeout_sec,
    }
