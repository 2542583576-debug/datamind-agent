"""T3.4：LangGraph 状态图，含 SQL 重试与答案数字一致性校验。"""
from __future__ import annotations

import os
from typing import Any, Callable

from langgraph.graph import END, START, StateGraph

from src.analytics import detect_anomalies
from src.tool_registry import get_tool, select_tool
from src.answer_guard import verify_answer_against_state
from src.config import Config
from src.exceptions import ConfigError, DataValidationError, LLMError
from src.llm_provider import FakeProvider, LLMProvider, get_provider
from src.intent import classify_question as rule_classify_question, high_confidence_intent
from src.query_engine import read_only_connection, run_sql
from src.sql_guard import validate_select
from src.sql_retry import MAX_RETRIES, repair_sql
from src.state import AgentState

_PROVIDER: LLMProvider | None = None


def get_graph_provider() -> LLMProvider:
    """惰性加载 Provider，避免 import 阶段因配置错误直接崩溃。"""
    global _PROVIDER
    if _PROVIDER is None:
        _PROVIDER = get_provider(Config.from_env())
    return _PROVIDER

LLM_MAX_ATTEMPTS = 2  # 首次 + 1 次重试
_FALLBACK_PROVIDER = FakeProvider()


def _call_with_recovery(
    name: str,
    fn: Callable[[], Any],
    fallback: Callable[[], Any],
) -> tuple[Any, str]:
    """LLM 调用失败时先重试，再降级到确定性规则。"""
    last_error: Exception | None = None

    for attempt in range(1, LLM_MAX_ATTEMPTS + 1):
        try:
            value = fn()
            notice = (
                f"{name}重试成功（第 {attempt} 次）"
                if attempt > 1
                else ""
            )
            return value, notice
        except LLMError as exc:
            last_error = exc
            continue
        except ConfigError as exc:
            last_error = exc
            break

    try:
        value = fallback()
        return value, (
            f"{name}失败后降级到确定性规则：{last_error}"
        )
    except Exception as exc:
        raise last_error or exc

def set_graph_provider(provider: LLMProvider | None) -> None:
    """供测试或调用方注入 Provider；传 None 恢复默认配置。"""
    global _PROVIDER
    _PROVIDER = provider

def classify_question(question: str) -> tuple[str, bool, str]:
    """意图识别入口：确定性红线规则优先，高置信问法规则覆盖，其余交给 Provider。"""
    intent, answerable, reason = rule_classify_question(question)
    if intent == "reject":
        return intent, answerable, reason

    # 故障注入评测必须真实调用 Provider，否则重试/降级无从触发。
    if os.getenv("DATAMIND_BYPASS_INTENT_RULES") == "1":
        return get_graph_provider().classify(question)

    override = high_confidence_intent(question)
    if override is not None:
        return override.intent, override.answerable, override.reject_reason

    return get_graph_provider().classify(question)


def generate_sql(intent: str, question: str) -> str:
    return get_graph_provider().generate_sql(intent, question)


def explain(state: dict[str, Any]) -> str:
    return get_graph_provider().explain(state)

def _add_trace(state: AgentState, node: str, detail: str) -> list[dict[str, Any]]:
    return list(state.get("trace", [])) + [{"node": node, "detail": detail}]


def classify_node(state: AgentState) -> dict[str, Any]:
    question = state["question"]
    notices = list(state.get("llm_fallbacks", []))

    try:
        result, notice = _call_with_recovery(
            "意图识别",
            lambda: classify_question(question),
            lambda: _FALLBACK_PROVIDER.classify(question),
        )
    except (LLMError, ConfigError) as exc:
        intent, answerable, reject_reason = (
            "reject",
            False,
            f"意图识别失败：{exc}",
        )
    else:
        intent, answerable, reject_reason = result
        if notice:
            notices.append(notice)

    return {
        "intent": intent,
        "answerable": answerable,
        "reject_reason": reject_reason,
        "llm_fallbacks": notices,
        "trace": _add_trace(state, "classify", f"intent={intent}, answerable={answerable}"),
    }


def plan_node(state: AgentState) -> dict[str, Any]:
    intent = state["intent"]
    question = state["question"]
    tool = select_tool(intent, question)

    if tool:
        plan = [
            f"选择确定性工具：{tool.name}（{tool.description}）",
            "生成工具 SQL",
            "AST 校验",
            "只读执行",
            "解释结果",
            "数字一致性校验",
        ]
    else:
        plan = [
            "生成 LLM SQL 草稿",
            "AST 校验",
            "只读执行",
            "解释结果",
            "数字一致性校验",
        ]

    return {
        "selected_tool": tool.name if tool else "",
        "plan": plan,
        "trace": _add_trace(
            state,
            "plan",
            f"selected_tool={tool.name if tool else 'llm_sql'}",
        ),
    }



def generate_sql_node(state: AgentState) -> dict[str, Any]:
    notices = list(state.get("llm_fallbacks", []))
    tool = get_tool(state.get("selected_tool", ""))

    if tool:
        sql = tool.sql_builder(state["question"])
        return {
            "sql": sql,
            "llm_fallbacks": notices,
            "trace": _add_trace(
                state,
                "generate_sql",
                f"已调用确定性工具：{tool.name}",
            ),
        }

    try:
        sql, notice = _call_with_recovery(
            "SQL 生成",
            lambda: generate_sql(state["intent"], state["question"]),
            lambda: _FALLBACK_PROVIDER.generate_sql(
                state["intent"],
                state["question"],
            ),
        )
    except (LLMError, ConfigError) as exc:
        reason = f"SQL 生成失败：{exc}"
        return {
            "sql": "",
            "error": str(exc),
            "reject_reason": reason,
            "llm_fallbacks": notices,
            "trace": _add_trace(state, "generate_sql", reason),
        }

    if notice:
        notices.append(notice)

    return {
        "sql": sql,
        "llm_fallbacks": notices,
        "trace": _add_trace(state, "generate_sql", "已生成 SQL 草稿（LLM Provider）"),
    }



def validate_sql_node(state: AgentState) -> dict[str, Any]:
    sql = state.get("sql", "")

    try:
        safe_sql = validate_select(sql, max_rows=1000)
    except DataValidationError as exc:
        reason = f"SQL 校验失败：{exc}"
        return {
            "safe_sql": "",
            "sql_validation": {"ok": False, "reason": str(exc)},
            "reject_reason": reason,
            "retry_reason": reason,
            "trace": _add_trace(state, "validate_sql", reason),
        }

    return {
        "safe_sql": safe_sql,
        "sql_validation": {"ok": True, "reason": ""},
        "reject_reason": "",
        "retry_reason": "",
        "trace": _add_trace(state, "validate_sql", "SQL 校验通过"),
    }


def retry_sql_node(state: AgentState) -> dict[str, Any]:
    bad_sql = state.get("sql", "")
    reason = (
        state.get("retry_reason")
        or state.get("reject_reason")
        or state.get("sql_validation", {}).get("reason", "")
    )
    attempt = int(state.get("retry_count", 0)) + 1

    decision = repair_sql(
        bad_sql=bad_sql,
        validation_reason=reason,
        intent=state.get("intent", "query"),
        question=state.get("question", ""),
    )

    history = list(state.get("retry_history", [])) + [
        {
            "attempt": attempt,
            "bad_sql": bad_sql,
            "reason": reason,
            "can_retry": decision.can_retry,
            "repaired_sql": decision.repaired_sql if decision.can_retry else "",
            "repair_reason": decision.reason,
        }
    ]

    if decision.can_retry:
        return {
            "sql": decision.repaired_sql,
            "retry_count": attempt,
            "retry_repairable": True,
            "retry_reason": decision.reason,
            "retry_history": history,
            "reject_reason": "",
            "trace": _add_trace(state, "retry_sql", decision.reason),
        }

    return {
        "retry_count": attempt,
        "retry_repairable": False,
        "retry_history": history,
        "reject_reason": f"SQL 校验失败且不可恢复：{decision.reason}",
        "trace": _add_trace(state, "retry_sql", decision.reason),
    }


def execute_node(state: AgentState) -> dict[str, Any]:
    try:
        cfg = Config.from_env()
        with read_only_connection(cfg.db_path) as conn:
            result = run_sql(conn, state["safe_sql"])
    except Exception as exc:
        reason = f"查询执行失败：{exc}"
        return {
            "error": str(exc),
            "reject_reason": reason,
            "trace": _add_trace(state, "execute", reason),
        }

    return {
        "query_result": result,
        "trace": _add_trace(state, "execute", f"row_count={result['row_count']}"),
    }


def compute_node(state: AgentState) -> dict[str, Any]:
    result = state["query_result"]

    computed: dict[str, Any] = {
        "row_count": result["row_count"],
        "columns": result["columns"],
    }

    if state.get("intent") == "anomaly":
        try:
            cfg = Config.from_env()
            with read_only_connection(cfg.db_path) as conn:
                anomaly = detect_anomalies(conn, limit=5)
            computed["anomaly_summary"] = anomaly["summary"]
        except Exception as exc:
            computed["anomaly_error"] = str(exc)

    return {
        "computed": computed,
        "trace": _add_trace(state, "compute", "已完成确定性结果整理"),
    }


def respond_node(state: AgentState) -> dict[str, Any]:
    notices = list(state.get("llm_fallbacks", []))

    try:
        answer, notice = _call_with_recovery(
            "结果解释",
            lambda: explain(state),
            lambda: _FALLBACK_PROVIDER.explain(state),
        )
    except (LLMError, ConfigError) as exc:
        reason = f"回答生成失败：{exc}"
        return {
            "answer": "",
            "error": str(exc),
            "reject_reason": reason,
            "llm_fallbacks": notices,
            "trace": _add_trace(state, "respond", reason),
        }

    if notice:
        notices.append(notice)

    return {
        "answer": answer,
        "llm_fallbacks": notices,
        "trace": _add_trace(state, "respond", "已生成最终回答"),
    }




def verify_answer_node(state: AgentState) -> dict[str, Any]:
    answer = state.get("answer", "")
    verification = verify_answer_against_state(answer, state)

    payload = {
        "ok": verification.ok,
        "answer_numbers": [str(number) for number in verification.answer_numbers],
        "unknown_numbers": [str(number) for number in verification.unknown_numbers],
        "unknown_entities": [str(entity) for entity in verification.unknown_entities],
        "reason": verification.reason,
    }

    if verification.ok:
        return {
            "answer_verification": payload,
            "trace": _add_trace(state, "verify_answer", verification.reason),
        }

    return {
        "answer_verification": payload,
        "reject_reason": verification.reason,
        "answer": "",
        "trace": _add_trace(state, "verify_answer", verification.reason),
    }


def reject_node(state: AgentState) -> dict[str, Any]:
    reason = state.get("reject_reason") or "当前问题无法回答。"

    return {
        "answer": f"抱歉，无法回答：{reason}",
        "trace": _add_trace(state, "reject", reason),
    }


def route_after_classify(state: AgentState) -> str:
    return "reject" if not state.get("answerable", False) else "plan"


def route_after_validate(state: AgentState) -> str:
    ok = state.get("sql_validation", {}).get("ok", False)
    if ok:
        return "execute"

    retry_count = int(state.get("retry_count", 0))
    if retry_count < MAX_RETRIES:
        return "retry_sql"

    return "reject"

def route_after_generate(state: AgentState) -> str:
    return "reject" if state.get("error") else "validate_sql"


def route_after_retry(state: AgentState) -> str:
    return "validate_sql" if state.get("retry_repairable") else "reject"

def route_after_respond(state: AgentState) -> str:
    return "reject" if state.get("error") else "verify_answer"


def route_after_execute(state: AgentState) -> str:
    return "reject" if state.get("error") else "compute"


def route_after_verify(state: AgentState) -> str:
    ok = state.get("answer_verification", {}).get("ok", False)
    return END if ok else "reject"


def build_graph():
    builder = StateGraph(AgentState)

    builder.add_node("classify", classify_node)
    builder.add_node("plan", plan_node)
    builder.add_node("generate_sql", generate_sql_node)
    builder.add_node("validate_sql", validate_sql_node)
    builder.add_node("retry_sql", retry_sql_node)
    builder.add_node("execute", execute_node)
    builder.add_node("compute", compute_node)
    builder.add_node("respond", respond_node)
    builder.add_node("verify_answer", verify_answer_node)
    builder.add_node("reject", reject_node)

    builder.add_edge(START, "classify")
    builder.add_conditional_edges("classify", route_after_classify)

    builder.add_edge("plan", "generate_sql")
    builder.add_conditional_edges("generate_sql", route_after_generate)
    builder.add_conditional_edges("validate_sql", route_after_validate)

    builder.add_conditional_edges("retry_sql", route_after_retry)

    builder.add_conditional_edges("execute", route_after_execute)
    builder.add_edge("compute", "respond")
    builder.add_conditional_edges("respond", route_after_respond)
    builder.add_conditional_edges("verify_answer", route_after_verify)

    builder.add_edge("reject", END)

    return builder.compile()


APP = build_graph()


def _provider_token_usage(provider: LLMProvider) -> dict[str, Any]:
    """兼容未实现 token_usage 的自定义 Provider（如测试 Stub）。"""
    fn = getattr(provider, "token_usage", None)
    if callable(fn):
        return fn()
    return {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0, "measured": False}


def run(question: str) -> AgentState:
    """给外部调用的简化入口。"""
    provider = get_graph_provider()
    initial_state: AgentState = {
        "question": question,
        "plan": [],
        "trace": [],
        "sql_validation": {},
        "retry_count": 0,
        "retry_history": [],
        "answer_verification": {},
        "llm_fallbacks": [],
        "token_usage": _provider_token_usage(provider),
    }
    final_state = APP.invoke(initial_state)
    # 所有 LLM 调用结束后统一写回最新快照（覆盖 classify/respond/降级路径）。
    final_state["token_usage"] = _provider_token_usage(provider)
    return final_state
