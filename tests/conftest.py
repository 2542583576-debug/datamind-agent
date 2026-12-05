"""测试环境隔离：单元测试确定性跑在 fake 模式，不受外部 LLM_MODE 污染。"""
import os

os.environ["LLM_MODE"] = "fake"

import pytest
import src.graph as graph
from src.llm_provider import FakeProvider


@pytest.fixture(autouse=True)
def _isolate_llm_provider():
    graph.set_graph_provider(FakeProvider())
    yield
    graph.set_graph_provider(None)
