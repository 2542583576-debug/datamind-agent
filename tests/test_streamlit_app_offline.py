"""T3.6：Streamlit 展示辅助函数离线测试。

不导入 streamlit，不启动 Web 服务，不联网。
"""
import pytest

import src.graph as graph
from app.state_view import (
    answer_text,
    build_chart_spec_from_state,
    result_table,
    safe_config_view,
    sql_view,
    summary_metrics,
    trace_nodes,
)
from src.config import Config
from src.exceptions import DataValidationError


def test_state_view_with_query_result():
    state = graph.run("查询各国家销售额前5")

    assert answer_text(state)
    assert "respond" in trace_nodes(state)
    assert "verify_answer" in trace_nodes(state)

    metrics = summary_metrics(state)
    assert metrics["answerable"] is True
    assert metrics["answer_ok"] is True
    assert metrics["row_count"] == 5

    result = result_table(state)
    assert result["row_count"] == 5
    assert result["columns"][0] == "Country"
    assert "revenue" in result["columns"]

    info = sql_view(state)
    assert info["validation"]["ok"] is True
    assert info["safe_sql"]


def test_chart_spec_from_state_uses_deterministic_result():
    state = graph.run("查询各国家销售额前5")

    spec = build_chart_spec_from_state(
        state,
        x="Country",
        y="revenue",
        chart_type="bar",
    )

    assert spec is not None
    assert spec["chart_type"] == "bar"
    assert spec["source"] == "deterministic_tool"
    assert spec["data"]["source_row_count"] == 5
    assert spec["data"]["rows"] == [
        list(row) for row in state["query_result"]["rows"]
    ]


def test_chart_spec_rejects_unknown_y():
    state = graph.run("查询各国家销售额前5")

    with pytest.raises(DataValidationError):
        build_chart_spec_from_state(
            state,
            x="Country",
            y="NotExist",
            chart_type="bar",
        )


def test_state_view_with_reject():
    state = graph.run("预测明年销售额")

    assert "抱歉" in answer_text(state)
    assert trace_nodes(state) == ["classify", "reject"]
    assert result_table(state)["row_count"] == 0
    assert build_chart_spec_from_state(
        state,
        x="Country",
        y="revenue",
    ) is None

    metrics = summary_metrics(state)
    assert metrics["answerable"] is False
    assert metrics["answer_ok"] is False
    assert metrics["reject_reason"]


def test_safe_config_view_hides_api_key():
    config = Config(
        llm_mode="real",
        qwen_api_key="sk-secret-should-not-appear",
    )

    view = safe_config_view(config)

    assert "qwen_api_key" not in view
    assert "sk-secret-should-not-appear" not in repr(view)
    assert view["llm_mode"] == "real"
