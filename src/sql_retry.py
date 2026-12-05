"""T3.3：SQL 校验失败后的有限重试规则。

原则：
1. 只修复确定性、安全的问题。
2. 写操作、内部表访问、文件函数访问一律不修复，直接拒答。
3. 修复后的 SQL 仍然必须重新经过 sql_guard 校验。
"""
from __future__ import annotations

import re
from dataclasses import dataclass

import sqlglot
from sqlglot import exp
from sqlglot.errors import ParseError

from src.schema import DERIVED_COLUMNS, QUERY_TABLE, RAW_COLUMNS
from src.exceptions import DataValidationError
from src.sql_guard import validate_select

MAX_RETRIES = 1

_SAFE_COLUMNS = tuple(spec.name for spec in RAW_COLUMNS) + tuple(DERIVED_COLUMNS)

_WRITE_PREFIX_RE = re.compile(
    r"^\s*(DROP|DELETE|UPDATE|INSERT|CREATE|ALTER|TRUNCATE|ATTACH|DETACH|COPY|PRAGMA|INSTALL|LOAD|VACUUM)\b",
    re.IGNORECASE,
)

_FORBIDDEN_FUNC_WORDS = (
    "read_csv", "readcsv", "read_csv_auto", "readcsvauto",
    "read_parquet", "readparquet", "parquet_scan", "parquetscan",
    "read_json", "readjson", "read_json_auto", "readjsonauto",
    "read_ndjson", "readndjson",
    "read_excel", "readexcel", "read_xlsx", "readxlsx",
    "read_text", "readtext", "read_blob", "readblob",
    "sqlite_scan", "sqlitescan",
    "postgres_scan", "postgresscan",
    "mysql_scan", "mysqlscan",
    "current_setting", "currentsetting", "getenv", "env",
    "pragma", "glob", "copy", "attach", "detach", "install", "load",
)



@dataclass(frozen=True)
class RetryDecision:
    can_retry: bool
    repaired_sql: str
    reason: str



def _is_hard_reject(sql: str) -> bool:
    """判断是否属于不允许自动修复的危险 SQL。"""
    stripped = sql.strip()
    if not stripped:
        return False

    if _WRITE_PREFIX_RE.match(stripped):
        return True

    lower = stripped.lower()

    if "raw_transactions" in lower:
        return True

    for word in _FORBIDDEN_FUNC_WORDS:
        if re.search(rf"\b{re.escape(word)}\b", lower):
            return True

    try:
        statements = sqlglot.parse(stripped, read="duckdb")
    except ParseError:
        return False

    if len(statements) > 1:
        return True

    return False


def _is_star_projection(node) -> bool:
    return (
        isinstance(node, exp.Star)
        or (isinstance(node, exp.Column) and isinstance(node.this, exp.Star))
    )


def _try_local_repair(sql: str) -> str | None:
    """尝试小范围修复；失败返回 None。"""
    try:
        tree = sqlglot.parse_one(sql, read="duckdb")
    except ParseError:
        return None

    if not isinstance(tree, exp.Select):
        return None

    tables = [table.name.lower() for table in tree.find_all(exp.Table)]
    if len(tables) != 1 or tables[0] != QUERY_TABLE:
        return None

    changed = False

    # 只在投影列全部是 * / t.* 时做确定性替换；
    # 混合表达式不修，避免丢掉用户的真实查询意图。
    stars = [node for node in tree.expressions if _is_star_projection(node)]
    if stars:
        if len(stars) != len(tree.expressions):
            return None
        tree.set(
            "expressions",
            [sqlglot.parse_one(f'"{col}"', read="duckdb") for col in _SAFE_COLUMNS],
        )
        changed = True


    # 修复非法 LIMIT：负数、字符串、表达式
    limit = tree.args.get("limit")
    if limit is not None:
        limit_expr = limit.args.get("expression")
        valid = (
            isinstance(limit_expr, exp.Literal)
            and str(limit_expr.this).isdigit()
            and int(limit_expr.this) >= 1
        )
        if not valid:
            tree.set("limit", exp.Limit(expression=exp.Literal.number(1000)))
            changed = True

    if not changed:
        return None

    return tree.sql(dialect="duckdb", comments=False)


def repair_sql(
    bad_sql: str,
    validation_reason: str,
    intent: str,
    question: str = "",
) -> RetryDecision:
    """只做确定性小修；不允许用模板 SQL 改写用户问题。"""
    if _is_hard_reject(bad_sql):
        return RetryDecision(
            can_retry=False,
            repaired_sql="",
            reason="安全边界：检测到写操作、内部表访问或文件函数访问，不允许自动修复。",
        )

    local_repaired = _try_local_repair(bad_sql)
    if not local_repaired:
        return RetryDecision(
            can_retry=False,
            repaired_sql="",
            reason="无法进行确定性修复；拒绝改用模板 SQL 改写用户问题。",
        )

    try:
        safe_sql = validate_select(local_repaired, max_rows=1000)
    except DataValidationError as exc:
        return RetryDecision(
            can_retry=False,
            repaired_sql="",
            reason=f"修复后仍无法通过 SQL 安全校验：{exc}",
        )

    return RetryDecision(
        can_retry=True,
        repaired_sql=safe_sql,
        reason=f"本地确定性修复成功：{validation_reason}",
    )
