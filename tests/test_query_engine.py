"""T2.2 只读查询引擎测试：用 T1.2 生成的真实库验证。"""
from pathlib import Path

import pytest

from src.exceptions import ConfigError, DataValidationError
from src.query_engine import read_only_connection, run_sql

DB = Path("data/retail.duckdb")


def test_connection_opens():
    with read_only_connection(DB) as conn:
        assert conn is not None


def test_valid_query_returns_structure():
    with read_only_connection(DB) as conn:
        result = run_sql(
            conn,
            "SELECT Country, COUNT(*) AS n FROM transactions "
            "GROUP BY Country ORDER BY n DESC LIMIT 5",
        )
    assert result["row_count"] == 5
    assert "Country" in result["columns"]
    assert "n" in result["columns"]


def test_limit_is_enforced():
    with read_only_connection(DB) as conn:
        result = run_sql(conn, "SELECT Country FROM transactions LIMIT 99999", max_rows=10)
    assert result["row_count"] == 10


def test_drop_blocked_by_validator():
    with read_only_connection(DB) as conn:
        with pytest.raises(DataValidationError):
            run_sql(conn, "DROP TABLE transactions")


def test_raw_table_blocked_by_validator():
    with read_only_connection(DB) as conn:
        with pytest.raises(DataValidationError):
            run_sql(conn, "SELECT * FROM raw_transactions LIMIT 1")


def test_read_only_connection_blocks_write():
    """绕过校验器直接写，也必须失败——验证第二层防线。"""
    with read_only_connection(DB) as conn:
        with pytest.raises(Exception):
            conn.execute("CREATE TABLE evil (x INT)")


def test_missing_database():
    with pytest.raises(ConfigError, match="数据库不存在"):
        with read_only_connection(Path("data/nope.duckdb")):
            pass
def test_transactions_is_view():
    with read_only_connection(DB) as conn:
        row = conn.execute(
            "SELECT table_type FROM information_schema.tables "
            "WHERE lower(table_name) = 'transactions'"
        ).fetchone()
    assert row is not None
    assert row[0].upper() == "VIEW"
