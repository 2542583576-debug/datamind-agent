"""P1：Provider 重试、确定性降级与最终拒答测试。"""
import pytest

import src.graph as graph
from src.exceptions import LLMError
from src.llm_provider import FakeProvider


@pytest.fixture(autouse=True)
def _reset_provider():
    yield
    graph.set_graph_provider(None)


class StubProvider:
    def __init__(self):
        self.calls = []

    def classify(self, question):
        self.calls.append("classify")
        return "stats", True, ""

    def generate_sql(self, intent, question):
        self.calls.append("generate_sql")
        return "SELECT COUNT(*) AS row_count FROM transactions"

    def explain(self, state):
        self.calls.append("explain")
        return "统计完成。"


class FlakyProvider(FakeProvider):
    def __init__(self):
        self.calls = 0

    def classify(self, question):
        self.calls += 1
        if self.calls == 1:
            raise LLMError("临时故障")
        return super().classify(question)


class FailingProvider(FakeProvider):
    def classify(self, question):
        raise LLMError("持续故障")


def test_graph_uses_injected_provider():
    stub = StubProvider()
    graph.set_graph_provider(stub)

    state = graph.run("任意问题")

    assert stub.calls == ["classify", "explain"]
    assert state["selected_tool"] == "overview"
    assert state["intent"] == "stats"
    assert state["answer"] == "统计完成。"


def test_provider_retry_succeeds():
    provider = FlakyProvider()
    graph.set_graph_provider(provider)

    state = graph.run("统计销售额")

    assert provider.calls == 2
    assert state["answerable"] is True
    assert any("重试成功" in item for item in state["llm_fallbacks"])
    assert "抱歉" not in state["answer"]


def test_provider_failure_falls_back_to_deterministic_rules():
    graph.set_graph_provider(FailingProvider())

    state = graph.run("统计销售额")

    assert state["answerable"] is True
    assert any("降级到确定性规则" in item for item in state["llm_fallbacks"])
    assert "抱歉" not in state["answer"]


def test_unrecoverable_provider_failure_still_rejects(monkeypatch):
    def boom(question):
        raise LLMError("降级也失败")

    graph.set_graph_provider(FailingProvider())
    monkeypatch.setattr(graph._FALLBACK_PROVIDER, "classify", boom)

    state = graph.run("统计销售额")

    assert state["answerable"] is False
    assert "抱歉" in state["answer"]
    assert [item["node"] for item in state["trace"]] == ["classify", "reject"]
