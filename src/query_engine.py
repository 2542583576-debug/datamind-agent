"""T2.2 受限只读查询引擎。

安全边界：
1. 连接层：read_only=True —— 即使 SQL 绕过校验也写不了库
2. 校验层：validate_select() —— 单表、白名单列、强制 LIMIT
3. 结果层：返回结构化 dict，不暴露数据库游标
"""
from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

import duckdb

from src.exceptions import ConfigError, QueryExecutionError
from src.sql_guard import validate_select


@contextmanager
def read_only_connection(db_path: Path) -> Iterator[duckdb.DuckDBPyConnection]:
    """打开只读连接，用完自动关闭。

    用 contextmanager 而不是裸 connect()，保证异常时连接也被释放。
    """
    if not db_path.exists():
        raise ConfigError(f"数据库不存在：{db_path}。请先运行清洗脚本 T1.2。")
    conn = duckdb.connect(str(db_path), read_only=True)
    try:
        yield conn
    finally:
        conn.close()


def run_sql(conn: duckdb.DuckDBPyConnection, sql: str, max_rows: int = 1000) -> dict[str, Any]:
    """校验并执行 SQL，返回结构化结果。

    所有 SQL 必须先过 validate_select，模型无法绕过这一步。
    """
    safe_sql = validate_select(sql, max_rows=max_rows)
    try:
        result = conn.execute(safe_sql)
        columns = [d[0] for d in result.description]
        rows = result.fetchall()
    except Exception as exc:
        # 包成自定义异常，让上层能区别"用户 SQL 错"和"系统故障"
        raise QueryExecutionError(f"查询执行失败：{exc}") from exc
    return {
        "columns": columns,
        "rows": rows,
        "row_count": len(rows),
    }
