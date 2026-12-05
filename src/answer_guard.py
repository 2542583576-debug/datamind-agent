"""T3.4：最终回答数字一致性校验。

原则：
1. 回答里的数字必须来自确定性结果。
2. 不允许 LLM 重新计算或编造数字。
3. 校验失败走拒答，不进入最终答案。
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any


_NUMBER_RE = re.compile(r"[-+]?\d[\d,]*(?:\.\d+)?")

_ENTITY_RE = re.compile(r"\b[A-Za-z0-9_]*[A-Za-z][A-Za-z0-9_]*\b")

_ENTITY_STOPWORDS = frozenset({
    "agent", "datamind", "sql", "llm", "qa", "ok", "none", "null",
    "true", "false", "yes", "no",
    "select", "from", "where", "limit", "group", "by", "order",
    "desc", "asc", "distinct",
    "count", "sum", "avg", "min", "max", "round", "coalesce",
    "case", "when", "then", "end",
    "country", "product", "stock", "code", "customer", "invoice",
    "month", "revenue", "row", "rows", "total", "net", "valid",
    "sales", "top", "query", "stats", "anomaly", "chart",
    "gbp", "usd", "cny", "rmb",
})


@dataclass(frozen=True)
class NumberVerification:
    ok: bool
    answer_numbers: tuple[Decimal, ...]
    unknown_numbers: tuple[Decimal, ...]
    reason: str
    unknown_entities: tuple[str, ...] = ()



def _to_decimal(text: str) -> Decimal | None:
    """把提取出的数字文本标准化成 Decimal。"""
    cleaned = text.replace(",", "")

    try:
        value = Decimal(cleaned)
    except InvalidOperation:
        return None

    if not value.is_finite():
        return None

    return value


def extract_numbers(text: str) -> set[Decimal]:
    """从字符串中抽取整数、小数、负数、千分位数字。"""
    if not isinstance(text, str):
        return set()

    result: set[Decimal] = set()
    for match in _NUMBER_RE.finditer(text):
        value = _to_decimal(match.group(0))
        if value is not None:
            result.add(value)

    return result


def _as_decimal(value: Any) -> Decimal | None:
    """把单个标量转成 Decimal；bool 不算数字。"""
    if value is None or isinstance(value, bool):
        return None

    if isinstance(value, int):
        return Decimal(value)

    if isinstance(value, float):
        if not math.isfinite(value):
            return None
        return Decimal(str(value))

    if isinstance(value, Decimal):
        return value if value.is_finite() else None

    return None


def allowed_numbers_from_sources(*sources: Any) -> set[Decimal]:
    """从确定性结果中收集所有允许出现的数字。"""
    allowed: set[Decimal] = set()

    def visit(value: Any) -> None:
        number = _as_decimal(value)
        if number is not None:
            allowed.add(number)
            return

        if isinstance(value, (datetime, date)):
            allowed.update(extract_numbers(value.isoformat()))
            return

        if isinstance(value, str):
            allowed.update(extract_numbers(value))
            return

        if isinstance(value, dict):
            for key, item in value.items():
                visit(key)
                visit(item)
            return

        if isinstance(value, (list, tuple, set)):
            for item in value:
                visit(item)

    for source in sources:
        visit(source)

    return allowed

def _entity_tokens(text: str) -> set[str]:
    return {
        token.casefold()
        for token in _ENTITY_RE.findall(text)
        if token.casefold() not in _ENTITY_STOPWORDS
    }


def allowed_entities_from_sources(*sources: Any) -> set[str]:
    """从确定性结果中收集允许出现的实体文本。"""
    allowed: set[str] = set()

    def visit(value: Any) -> None:
        if value is None or isinstance(value, (bool, int, float, Decimal)):
            return

        if isinstance(value, (datetime, date)):
            allowed.update(_entity_tokens(value.isoformat()))
            return

        if isinstance(value, str):
            allowed.update(_entity_tokens(value))
            return

        if isinstance(value, dict):
            for key, item in value.items():
                visit(key)
                visit(item)
            return

        if isinstance(value, (list, tuple, set)):
            for item in value:
                visit(item)

    for source in sources:
        visit(source)

    return allowed

def verify_answer_numbers(
    answer: str,
    allowed_numbers: set[Decimal] | tuple[Decimal, ...],
    allowed_entities: set[str] | tuple[str, ...] | None = None,
) -> NumberVerification:
    """检查回答中的数字与实体是否都来自确定性结果。"""
    answer_numbers = extract_numbers(answer)
    allowed = set(allowed_numbers)
    unknown_numbers = answer_numbers - allowed

    answer_entities: set[str] = set()
    unknown_entities: set[str] = set()

    if allowed_entities is not None:
        answer_entities = _entity_tokens(answer)
        entity_allow = {token.casefold() for token in allowed_entities}
        unknown_entities = answer_entities - entity_allow

    if unknown_numbers or unknown_entities:
        reasons: list[str] = []

        if unknown_numbers:
            unknown_text = ", ".join(str(number) for number in sorted(unknown_numbers))
            reasons.append(
                f"答案中存在无法追溯到确定性结果的数字：{unknown_text}"
            )

        if unknown_entities:
            entity_text = ", ".join(sorted(unknown_entities))
            reasons.append(
                f"答案中存在无法追溯到确定性结果的实体：{entity_text}"
            )

        return NumberVerification(
            ok=False,
            answer_numbers=tuple(sorted(answer_numbers)),
            unknown_numbers=tuple(sorted(unknown_numbers)),
            unknown_entities=tuple(sorted(unknown_entities)),
            reason="；".join(reasons),
        )

    return NumberVerification(
        ok=True,
        answer_numbers=tuple(sorted(answer_numbers)),
        unknown_numbers=(),
        unknown_entities=(),
        reason="数字一致性校验通过",
    )
def verify_answer_against_state(answer: str, state: dict[str, Any]) -> NumberVerification:
    """用 query_result + computed 作为唯一数字与实体来源。"""
    allowed_numbers = allowed_numbers_from_sources(
        state.get("query_result", {}),
        state.get("computed", {}),
    )
    allowed_entities = allowed_entities_from_sources(
        state.get("query_result", {}),
        state.get("computed", {}),
    )
    return verify_answer_numbers(answer, allowed_numbers, allowed_entities)
