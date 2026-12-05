"""T2.1 SQL 校验器测试：不连数据库，纯 AST 行为验证。"""
import pytest

from src.exceptions import DataValidationError
from src.sql_guard import validate_select

MAX = 1000


def test_valid_select_keeps_limit():
    out = validate_select(
        "SELECT Country, SUM(Revenue) AS revenue FROM transactions "
        "GROUP BY Country ORDER BY revenue DESC LIMIT 5", MAX)
    assert "LIMIT 5" in out
    assert "transactions" in out


def test_missing_limit_injected():
    out = validate_select("SELECT Country FROM transactions", MAX)
    assert "LIMIT 1000" in out


def test_limit_clamped():
    out = validate_select("SELECT Country FROM transactions LIMIT 99999", MAX)
    assert "LIMIT 1000" in out


def test_count_star_allowed():
    out = validate_select("SELECT COUNT(*) AS n FROM transactions", MAX)
    assert "COUNT(*)" in out.upper().replace(" ", "")


def test_comment_with_drop_is_harmless():
    out = validate_select(
        "SELECT Country FROM transactions -- DROP TABLE transactions", MAX)
    assert "DROP" not in out.upper()


@pytest.mark.parametrize("sql", [
    "DROP TABLE transactions",
    "DELETE FROM transactions",
    "UPDATE transactions SET Country='X'",
    "INSERT INTO transactions VALUES (1)",
    "CREATE TABLE evil AS SELECT 1",
    "SELECT * FROM transactions",
    "SELECT t.* FROM transactions t",
    "SELECT * FROM raw_transactions",
    "SELECT Country FROM raw_transactions",
    "SELECT a.Country FROM transactions a JOIN transactions b ON 1=1",
    "SELECT Country FROM (SELECT Country FROM transactions) t",
    "SELECT Country FROM transactions; DROP TABLE transactions",
    "SELECT read_csv('/etc/passwd') FROM transactions",
    "SELECT read_csv_auto('/etc/passwd') FROM transactions",
    "SELECT parquet_scan('/etc/passwd') FROM transactions",
    "SELECT sqlite_scan('/etc/passwd') FROM transactions",
    "SELECT getenv('HOME') FROM transactions",
    "SELECT NonExistColumn FROM transactions",
    "WITH x AS (SELECT Country FROM transactions) SELECT Country FROM x",
    "SELECT Country FROM transactions UNION SELECT Country FROM transactions",
    "SELECT Country FROM transactions LIMIT -1",
    "SELECT Country FROM transactions LIMIT 'abc'",
    "this is not sql",
])
def test_rejected(sql):
    with pytest.raises(DataValidationError):
        validate_select(sql, MAX)

def test_allowed_functions_still_work():
    out = validate_select(
        "SELECT strftime(InvoiceDate, '%Y-%m') AS month, "
        "ROUND(AVG(Revenue), 2) AS avg_revenue "
        "FROM transactions GROUP BY 1",
        MAX,
    )
    assert "LIMIT 1000" in out


def test_malformed_quote_is_rejected_not_crash():
    with pytest.raises(DataValidationError):
        validate_select("'; DROP TABLE transactions;--")
