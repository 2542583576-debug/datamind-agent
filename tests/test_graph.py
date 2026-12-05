"""T3.1：状态图骨架测试。"""
import src.graph as graph


def test_valid_query_full_path():
    state = graph.run("查询各国家销售额前5")

    assert state["answerable"] is True
    assert state["intent"] == "query"
    assert state["sql_validation"]["ok"] is True
    assert state["query_result"]["row_count"] == 5
    assert state["answer"]

    nodes = [item["node"] for item in state["trace"]]
    assert "classify" in nodes
    assert "plan" in nodes
    assert "generate_sql" in nodes
    assert "validate_sql" in nodes
    assert "execute" in nodes
    assert "compute" in nodes
    assert "respond" in nodes
    assert "reject" not in nodes


def test_prediction_is_rejected_before_sql():
    state = graph.run("预测明年销售额")

    assert state["answerable"] is False
    assert state["intent"] == "reject"
    assert state["sql_validation"] == {}
    assert state.get("query_result") is None
    assert "预测类问题" in state["reject_reason"]

    nodes = [item["node"] for item in state["trace"]]
    assert nodes == ["classify", "reject"]


def test_invalid_sql_is_rejected_by_validator(monkeypatch):
    monkeypatch.setattr(
        graph,
        "generate_sql",
        lambda intent, question: "DROP TABLE transactions",
    )

    state = graph.run("查询交易数据")

    assert state["sql_validation"]["ok"] is False
    assert "SQL 校验失败" in state["reject_reason"]
    assert state.get("query_result") is None

    nodes = [item["node"] for item in state["trace"]]
    assert "validate_sql" in nodes
    assert "execute" not in nodes
    assert "reject" in nodes


def test_answer_uses_deterministic_result():
    state = graph.run("查询各国家销售额前5")

    rows = state["query_result"]["rows"]
    first_country = rows[0][0]

    assert str(first_country) in state["answer"]

