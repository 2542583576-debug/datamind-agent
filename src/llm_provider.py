"""T3.5：LLM Provider 抽象层。

职责：
1. fake 模式：继续使用本地规则，保证离线测试稳定。
2. real 模式：调用 Qwen，但输出仍受程序校验约束。

LLM 只能做：
- 意图识别
- SQL 草稿
- 结果解释

程序仍然负责：
- SQL AST 校验
- 只读执行
- 统计计算
- 数字一致性校验
"""
from __future__ import annotations
from src.analytics import VALID_SALES_CONDITION

import json
from typing import Any, Protocol

from src.config import Config
from src.exceptions import ConfigError, LLMError
from src.fake_llm import explain as fake_explain
from src.fake_llm import generate_sql as fake_generate_sql
from src.intent import classify_question as fake_classify
from src.llm_client import QwenClient
from src.schema import DERIVED_COLUMNS, QUERY_TABLE, RAW_COLUMNS


class LLMProvider(Protocol):
    def classify(self, question: str) -> tuple[str, bool, str]: ...
    def generate_sql(self, intent: str, question: str) -> str: ...
    def explain(self, state: dict[str, Any]) -> str: ...
    def token_usage(self) -> dict[str, Any]: ...


class FakeProvider:
    """离线假模型：保持 T3.1-T3.4 行为不变。"""

    def classify(self, question: str) -> tuple[str, bool, str]:
        return fake_classify(question)

    def generate_sql(self, intent: str, question: str) -> str:
        return fake_generate_sql(intent, question)

    def explain(self, state: dict[str, Any]) -> str:
        return fake_explain(state)

    def token_usage(self) -> dict[str, Any]:
        # fake 模式不调用真实 API，Token 未测量，不能伪报为 0 消耗。
        return {
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "total_tokens": 0,
            "measured": False,
        }


class QwenProvider:
    """真实 Qwen Provider。"""

    def __init__(self, client: QwenClient):
        self.client = client

    def _schema_text(self) -> str:
        columns = [spec.name for spec in RAW_COLUMNS] + list(DERIVED_COLUMNS)
        return (
            f"表名：{QUERY_TABLE}\n"
            f"可用字段：{', '.join(columns)}\n"
            "规则：只能查询 transactions；禁止 raw_transactions；"
            "禁止多表 JOIN、子查询、CTE、UNION；禁止 SELECT *；"
            "必须显式列字段；必须单表 SELECT；LIMIT 不超过 1000。"
            f"销售额统计统一口径：{VALID_SALES_CONDITION}。\n"

        )

    def classify(self, question: str) -> tuple[str, bool, str]:
        system = (
            "你是 DataMind Agent 的意图识别器。\n"
            "只能输出 JSON，格式："
            "{\"intent\":\"query\",\"answerable\":true,\"reject_reason\":\"\"}\n"
            "intent 只能是 query / stats / anomaly / chart / reject。\n"
            "预测、未来、归因、原因、外部数据、隐私信息必须 reject。\n"
            "本 Agent 只分析已导入的交易事实表，不做预测和因果推断。\n"
            "- 按月展示销售额趋势 → chart\n"
        )
        user = f"用户问题：{question}"

        data = self.client.chat_json([
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ])

        intent = str(data.get("intent", "reject")).strip().lower()
        answerable_raw = data.get("answerable", False)
        reject_reason = str(data.get("reject_reason", "")).strip()

        if isinstance(answerable_raw, str):
            answerable = answerable_raw.strip().lower() in {"true", "1", "yes", "y", "可回答"}
        else:
            answerable = bool(answerable_raw)

        return self._normalize_classification(intent, answerable, reject_reason)

    def generate_sql(self, intent: str, question: str) -> str:
        system = (
            "你是 DataMind Agent 的 SQL 草稿生成器。\n"
            "只能输出 JSON，格式："
            "{\"sql\":\"SELECT Country FROM transactions LIMIT 5\"}\n"
            "不要执行 SQL，不要解释，不要输出 Markdown 以外的文字。\n"
            "SQL 必须是 DuckDB 单表 SELECT，只能查 transactions。\n"
            "禁止写操作、禁止 SELECT *、禁止 raw_transactions、"
            "禁止 JOIN、子查询、CTE、UNION、文件函数。\n"
            "如无明确 LIMIT，请加 LIMIT，且不超过 1000。\n\n"
            + self._schema_text()
        )
        user = f"意图：{intent}\n用户问题：{question}"

        data = self.client.chat_json([
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ])

        sql = data.get("sql")
        if not isinstance(sql, str) or not sql.strip():
            raise LLMError("Qwen 未返回有效 SQL")

        return sql.strip().rstrip(";").strip()

    def explain(self, state: dict[str, Any]) -> str:
        system = (
            "你是 DataMind Agent 的结果解释器。\n"
            "只能输出 JSON，格式：{\"answer\":\"中文回答\"}\n"
            "只能根据 facts 中的确定性结果解释。\n"
            "禁止重新计算数字，禁止补充 facts 中不存在的数字。\n"
            "回答要简洁、准确、中文。"
        )

        facts = {
            "intent": state.get("intent"),
            "question": state.get("question"),
            "query_result": state.get("query_result"),
            "computed": state.get("computed"),
        }

        user = "facts:\n" + json.dumps(
            facts,
            ensure_ascii=False,
            default=str,
        )[:8000]

        data = self.client.chat_json([
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ])

        answer = data.get("answer")
        if not isinstance(answer, str) or not answer.strip():
            raise LLMError("Qwen 未返回有效回答")

        answer = answer.strip()

        # P1：模型不得引入 facts 之外的数字/实体；发现幻觉即降级到确定性模板。
        from src.answer_guard import verify_answer_against_state
        verification = verify_answer_against_state(answer, state)
        if not verification.ok:
            return fake_explain(state)

        return answer

    def token_usage(self) -> dict[str, Any]:
        return self.client.token_usage()

    @staticmethod
    def _normalize_classification(
        intent: str,
        answerable: bool,
        reject_reason: str,
    ) -> tuple[str, bool, str]:
        allowed = {"query", "stats", "anomaly", "chart", "reject"}

        if intent not in allowed:
            return (
                "reject",
                False,
                f"模型返回未知意图：{intent}",
            )

        if intent == "reject" or not answerable:
            return (
                "reject",
                False,
                reject_reason or "模型判断该问题超出当前能力范围。",
            )

        return intent, True, ""


def get_provider(config: Config | None = None) -> LLMProvider:
    """根据配置返回 fake 或 real Provider。"""
    cfg = config if config is not None else Config.from_env()
    mode = cfg.llm_mode.strip().lower()

    if mode == "fake":
        return FakeProvider()

    if mode == "real":
        if not cfg.qwen_api_key:
            raise ConfigError(
                "real 模式需要 API Key：请设置 QWEN_API_KEY 或 DASHSCOPE_API_KEY"
            )

        client = QwenClient(
            api_key=cfg.qwen_api_key,
            base_url=cfg.qwen_base_url,
            model=cfg.qwen_model,
            timeout_sec=cfg.query_timeout_sec,
            temperature=cfg.qwen_temperature,
        )
        return QwenProvider(client)

    raise ConfigError(f"LLM_MODE 只能是 fake 或 real，当前为：{mode}")
