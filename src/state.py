"""T3.4：Agent 状态定义。"""
from __future__ import annotations

from typing import Any, TypedDict


class AgentState(TypedDict, total=False):
    question: str

    intent: str
    answerable: bool
    reject_reason: str

    plan: list[str]
    selected_tool: str

    sql: str
    safe_sql: str
    sql_validation: dict[str, Any]

    retry_count: int
    retry_repairable: bool
    retry_reason: str
    retry_history: list[dict[str, Any]]

    query_result: dict[str, Any]
    computed: dict[str, Any]

    answer: str
    answer_verification: dict[str, Any]

    trace: list[dict[str, Any]]
    llm_fallbacks: list[str]
    token_usage: dict[str, Any]

    error: str
