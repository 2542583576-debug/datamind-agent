"""T3.4：答案数字一致性校验测试。"""
from decimal import Decimal

import src.graph as graph
from src.answer_guard import (
    allowed_numbers_from_sources,
    extract_numbers,
    verify_answer_numbers,
)


def test_extract_numbers_handles_thousands_decimal_and_negative():
    numbers = extract_numbers("共 1,067,371 行，收入 123.45，增长 -20.5")

    assert numbers == {
        Decimal("1067371"),
        Decimal("123.45"),
        Decimal("-20.5"),
    }


def test_allowed_numbers_from_result():
    payload = {
        "columns": ["Country", "revenue"],
        "rows": [
            ("UK", 100.5),
            ("USA", 50),
        ],
        "row_count": 2,
    }

    allowed = allowed_numbers_from_sources(payload, {"extra": 7})

    assert Decimal("100.5") in allowed
    assert Decimal("50") in allowed
    assert Decimal("2") in allowed
    assert Decimal("7") in allowed


def test_verify_answer_ok_when_numbers_from_result():
    allowed = {
        Decimal("100.5"),
        Decimal("2"),
    }

    result = verify_answer_numbers("收入为 100.5，共 2 行。", allowed)

    assert result.ok is True
    assert result.unknown_numbers == ()


def test_verify_answer_rejects_unknown_number():
    allowed = {
        Decimal("100.5"),
        Decimal("2"),
    }

    result = verify_answer_numbers("收入为 100.5，共 999 行。", allowed)

    assert result.ok is False
    assert Decimal("999") in result.unknown_numbers
    assert "无法追溯" in result.reason


def test_verify_answer_allows_number_embedded_in_string():
    payload = {
        "columns": ["StockCode", "revenue"],
        "rows": [("Stock85123A", 10)],
        "row_count": 1,
    }

    allowed = allowed_numbers_from_sources(payload)
    result = verify_answer_numbers("商品 85123 有 10 行。", allowed)

    assert result.ok is True
    assert result.unknown_numbers == ()


def test_graph_valid_answer_passes_verify():
    state = graph.run("查询各国家销售额前5")

    assert state["answer_verification"]["ok"] is True
    assert "verify_answer" in [item["node"] for item in state["trace"]]
    assert "reject" not in [item["node"] for item in state["trace"]]


def test_graph_rejects_hallucinated_answer(monkeypatch):
    monkeypatch.setattr(
        graph,
        "explain",
        lambda state: "查询完成，共返回 999999 行。",
    )

    state = graph.run("查询各国家销售额前5")

    assert state["answer_verification"]["ok"] is False
    assert "999999" in state["answer_verification"]["unknown_numbers"]
    assert "抱歉" in state["answer"]

    nodes = [item["node"] for item in state["trace"]]
    assert "verify_answer" in nodes
    assert "reject" in nodes

def test_entity_hallucination_is_rejected():
    result = verify_answer_numbers(
        "排名第一的国家是 FR，收入为 100.5。",
        {Decimal("100.5")},
        {"uk"},
    )

    assert result.ok is False
    assert "fr" in result.unknown_entities


def test_graph_rejects_hallucinated_entity(monkeypatch):
    monkeypatch.setattr(
        graph,
        "explain",
        lambda state: "排名第一的国家是 ZZZZZZ。",
    )

    state = graph.run("查询各国家销售额前5")

    assert state["answer_verification"]["ok"] is False
    assert "zzzzzz" in state["answer_verification"]["unknown_entities"]
    assert "抱歉" in state["answer"]

