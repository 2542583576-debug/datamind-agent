"""P1：证明 Graph 的数据库连接读取环境变量，而不是默认 Config()。"""
from pathlib import Path

import src.graph as graph


class DummyConn:
    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


def test_graph_execute_uses_config_from_env(monkeypatch):
    seen = {}

    def fake_reader(path):
        seen["path"] = path
        return DummyConn()

    monkeypatch.setenv("DB_PATH", "data/custom.duckdb")
    monkeypatch.setattr(graph, "read_only_connection", fake_reader)
    monkeypatch.setattr(
        graph,
        "run_sql",
        lambda conn, sql: {"columns": [], "rows": [], "row_count": 0},
    )
    graph.set_graph_provider(None)

    state = graph.run("查询交易数据")

    assert seen["path"] == Path("data/custom.duckdb")
    assert state["sql_validation"]["ok"] is True
