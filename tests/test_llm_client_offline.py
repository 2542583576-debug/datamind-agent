"""T3.5：LLM Provider 与 Qwen Client 离线测试。

不联网、不调用真实 API。
"""
import json

import pytest

from src.config import Config
from src.exceptions import ConfigError
from src.llm_client import QwenClient
from src.llm_provider import FakeProvider, QwenProvider, get_provider


class StubClient:
    def __init__(self, responses):
        self.responses = list(responses)

    def chat_json(self, messages):
        return self.responses.pop(0)


def test_default_provider_is_fake():
    provider = get_provider(Config())

    assert isinstance(provider, FakeProvider)


def test_real_mode_requires_api_key():
    with pytest.raises(ConfigError):
        get_provider(Config(llm_mode="real", qwen_api_key=""))


def test_qwen_client_chat_json_parses_fenced_json(monkeypatch):
    monkeypatch.setattr(
        QwenClient,
        "chat",
        lambda self, messages: '```json\n{"intent":"query"}\n```',
    )

    client = QwenClient(api_key="sk-test")

    assert client.chat_json([{"role": "user", "content": "hi"}])["intent"] == "query"


def test_qwen_client_chat_calls_compatible_endpoint(monkeypatch):
    captured = {}

    class FakeResponse:
        def read(self):
            payload = {
                "choices": [
                    {
                        "message": {
                            "content": "hello",
                        }
                    }
                ]
            }
            return json.dumps(payload).encode("utf-8")

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

    def fake_urlopen(request, timeout):
        captured["url"] = request.full_url
        captured["payload"] = json.loads(request.data.decode("utf-8"))
        return FakeResponse()

    monkeypatch.setattr(
        "src.llm_client.urllib.request.urlopen",
        fake_urlopen,
    )

    client = QwenClient(api_key="sk-test")
    text = client.chat([
        {"role": "system", "content": "system"},
        {"role": "user", "content": "hi"},
    ])

    assert text == "hello"
    assert captured["url"].endswith("/chat/completions")
    assert captured["payload"]["model"] == "qwen-plus"
    assert captured["payload"]["stream"] is False


def test_qwen_provider_classify_parses_json():
    provider = QwenProvider(StubClient([
        {
            "intent": "stats",
            "answerable": True,
            "reject_reason": "",
        }
    ]))

    result = provider.classify("统计销售额")

    assert result == ("stats", True, "")


def test_qwen_provider_classify_forces_reject():
    provider = QwenProvider(StubClient([
        {
            "intent": "query",
            "answerable": False,
            "reject_reason": "不能回答",
        }
    ]))

    result = provider.classify("预测明年销售额")

    assert result == ("reject", False, "不能回答")


def test_qwen_provider_generate_sql_cleans_semicolon():
    provider = QwenProvider(StubClient([
        {
            "sql": "SELECT Country FROM transactions LIMIT 5;",
        }
    ]))

    sql = provider.generate_sql("query", "查询各国家销售额前5")

    assert sql == "SELECT Country FROM transactions LIMIT 5"


def test_qwen_provider_explain_returns_answer():
    provider = QwenProvider(StubClient([
        {
            "answer": "查询完成，共返回 1 行。",  # 与 state.query_result.row_count 一致
        }
    ]))

    answer = provider.explain({
        "intent": "query",
        "question": "查询各国家销售额前5",
        "query_result": {
            "columns": ["Country", "revenue"],
            "rows": [("UK", 100.0)],
            "row_count": 1,
        },
        "computed": {},
    })

    assert answer == "查询完成，共返回 1 行。"

def test_qwen_provider_explain_downgrades_hallucinated_answer():
    provider = QwenProvider(StubClient([
        {"answer": "查询完成，共返回 999999 行。"}
    ]))

    answer = provider.explain({
        "intent": "query",
        "question": "查询各国家销售额前5",
        "query_result": {
            "columns": ["Country", "revenue"],
            "rows": [("UK", 100.0)],
            "row_count": 1,
        },
        "computed": {},
    })

    assert "999999" not in answer
    assert "1 行" in answer


def test_fake_provider_token_usage_is_not_measured():
    usage = FakeProvider().token_usage()

    assert usage["measured"] is False
    assert usage["total_tokens"] == 0


def test_qwen_client_accumulates_usage_from_response(monkeypatch):
    class FakeResponse:
        def __init__(self, payload):
            self.payload = payload

        def read(self):
            return json.dumps(self.payload).encode("utf-8")

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

    payloads = [
        {
            "choices": [{"message": {"content": '{"intent":"query"}'}}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 3, "total_tokens": 13},
        },
        {
            "choices": [{"message": {"content": '{"answer":"ok"}'}}],
            "usage": {"input_tokens": 7, "output_tokens": 2, "total_tokens": 9},
        },
    ]
    calls = {"n": 0}

    def fake_urlopen(request, timeout):
        response = FakeResponse(payloads[calls["n"]])
        calls["n"] += 1
        return response

    monkeypatch.setattr(
        "src.llm_client.urllib.request.urlopen",
        fake_urlopen,
    )

    client = QwenClient(api_key="sk-test")
    client.chat_json([{"role": "user", "content": "q1"}])
    client.chat_json([{"role": "user", "content": "q2"}])

    usage = client.token_usage()

    assert usage["measured"] is True
    assert usage["prompt_tokens"] == 17
    assert usage["completion_tokens"] == 5
    assert usage["total_tokens"] == 22


def test_qwen_provider_exposes_client_token_usage():
    class StubWithUsage(StubClient):
        def token_usage(self):
            return {"measured": True, "total_tokens": 42}

    provider = QwenProvider(StubWithUsage([
        {"intent": "stats", "answerable": True, "reject_reason": ""}
    ]))

    provider.classify("统计销售额")

    assert provider.token_usage()["total_tokens"] == 42
