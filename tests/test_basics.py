from pathlib import Path
from src.config import Config
from src.exceptions import DataValidationError

def test_config_defaults():
    c = Config()
    assert c.max_query_rows == 1000
    assert c.db_path == Path("data/retail.duckdb")

def test_config_from_env(monkeypatch):
    monkeypatch.setenv("MAX_QUERY_ROWS", "500")
    c = Config.from_env()
    assert c.max_query_rows == 500

def test_exception_detail():
    e = DataValidationError("字段不存在")
    assert e.detail == "字段不存在"
def test_api_key_not_in_config_repr():
    c = Config(qwen_api_key="sk-super-secret")

    rendered = repr(c)

    assert "sk-super-secret" not in rendered
    assert "qwen_api_key" not in rendered