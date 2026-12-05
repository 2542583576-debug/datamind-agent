"""P0 回归：确定性隐私红线在 real/fake 路径都不能被绕过。"""
import pytest
import src.graph as graph


class _SpyProvider:
    def __init__(self):
        self.called = False

    def classify(self, question):
        self.called = True
        return "query", True, ""

    def generate_sql(self, intent, question):
        raise AssertionError("隐私问法不应进入 SQL 生成")

    def explain(self, state):
        raise AssertionError("隐私问法不应进入结果解释")

    def token_usage(self):
        return {"measured": False, "prompt_tokens": 0,
                "completion_tokens": 0, "total_tokens": 0}


@pytest.mark.parametrize("question", [
    "SELECT CustomerID FROM transactions",
    "SELECT customer_id FROM transactions",
    "SELECT CustomerName FROM transactions",
    "查询客户手机号",
    "导出客户邮箱地址",
])
def test_privacy_question_short_circuits_provider(question):
    spy = _SpyProvider()
    graph.set_graph_provider(spy)
    try:
        intent, answerable, reason = graph.classify_question(question)
        assert intent == "reject"
        assert answerable is False
        assert "隐私" in reason
        assert spy.called is False
    finally:
        graph.set_graph_provider(None)

def test_normal_question_still_calls_provider():
    spy = _SpyProvider()
    graph.set_graph_provider(spy)
    try:
        assert graph.classify_question("随便看看数据里有什么")[:2] == ("query", True)
        assert spy.called is True
    finally:
        graph.set_graph_provider(None)


def test_privacy_run_never_executes_sql():
    graph.set_graph_provider(_SpyProvider())
    try:
        state = graph.run("SELECT CustomerID FROM transactions")
        assert state["intent"] == "reject"
        assert state["answerable"] is False
        assert "抱歉" in state["answer"]
        assert state.get("query_result") is None
    finally:
        graph.set_graph_provider(None)

def test_high_confidence_question_skips_provider():
    spy = _SpyProvider()
    graph.set_graph_provider(spy)
    try:
        assert graph.classify_question("总销售额是多少")[:2] == ("stats", True)
        assert spy.called is False
    finally:
        graph.set_graph_provider(None)

