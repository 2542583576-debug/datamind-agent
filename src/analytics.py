"""T2.3：确定性统计与规则式异常检测工具。

设计原则：
1. 所有数字都由 DuckDB SQL 计算，LLM 不参与计算。
2. 本模块里的 SQL 是固定 SQL，不接收用户输入的 SQL。
3. 对外暴露的统计函数返回 dict，方便 Agent 层读取。
4. 异常检测使用明确规则，输出 summary 和 samples。
"""
from __future__ import annotations

from typing import Any

import duckdb

from src.exceptions import DataValidationError, QueryExecutionError
from src.schema import QUERY_TABLE


# 有效销售口径：非取消、非退货、单价有效、Revenue 非空
VALID_SALES_CONDITION = (
    "NOT is_cancelled "
    "AND NOT is_return "
    "AND NOT is_invalid_price "
    "AND Revenue IS NOT NULL"
)


def _normalize_limit(limit: int, *, maximum: int = 1000) -> int:
    """把 limit 规范成正整数，并做上限钳制。"""
    try:
        n = int(limit)
    except (TypeError, ValueError) as exc:
        raise DataValidationError("limit 必须是整数") from exc

    if n < 1:
        raise DataValidationError("limit 必须 >= 1")

    return min(n, maximum)


def _fetch(conn: duckdb.DuckDBPyConnection, sql: str) -> dict[str, Any]:
    """执行固定统计 SQL，返回结构化结果。"""
    try:
        result = conn.execute(sql)
        columns = [d[0] for d in result.description]
        rows = result.fetchall()
    except Exception as exc:
        raise QueryExecutionError(f"统计查询执行失败：{exc}") from exc

    return {
        "columns": columns,
        "rows": rows,
        "row_count": len(rows),
    }


def _fetch_one_dict(conn: duckdb.DuckDBPyConnection, sql: str) -> dict[str, Any]:
    """执行单行统计 SQL，返回字段名到值的 dict。"""
    payload = _fetch(conn, sql)
    if payload["row_count"] != 1:
        raise QueryExecutionError("统计 SQL 应返回恰好 1 行，实际不符合")

    columns = payload["columns"]
    row = payload["rows"][0]
    return dict(zip(columns, row))


def _records(payload: dict[str, Any]) -> list[dict[str, Any]]:
    """把 columns + rows 转成 list[dict]，便于 Agent 层解释。"""
    columns = payload["columns"]
    return [dict(zip(columns, row)) for row in payload["rows"]]


def dataset_overview(conn: duckdb.DuckDBPyConnection) -> dict[str, Any]:
    """全表经营概览。

    返回：
    - 行数、发票数、客户数、商品数、国家数
    - 时间范围
    - 各类异常命中数
    - 净收入、有效销售额、有效订单数
    """
    sql = f"""
    SELECT
      COUNT(*) AS row_count,
      COUNT(DISTINCT InvoiceNo) AS invoice_count,
      COUNT(DISTINCT CASE WHEN has_customer THEN CustomerID END) AS customer_count,
      COUNT(DISTINCT StockCode) AS product_count,
      COUNT(DISTINCT Country) AS country_count,
      MIN(InvoiceDate) AS min_invoice_date,
      MAX(InvoiceDate) AS max_invoice_date,

      SUM(CASE WHEN is_cancelled THEN 1 ELSE 0 END) AS cancelled_count,
      SUM(CASE WHEN is_return THEN 1 ELSE 0 END) AS return_count,
      SUM(CASE WHEN is_invalid_price THEN 1 ELSE 0 END) AS invalid_price_count,
      SUM(CASE WHEN NOT has_customer THEN 1 ELSE 0 END) AS missing_customer_count,

      ROUND(COALESCE(SUM(Revenue), 0), 2) AS net_revenue,

      COUNT(DISTINCT CASE WHEN {VALID_SALES_CONDITION}
        THEN InvoiceNo END) AS valid_order_count,

      ROUND(
        COALESCE(
          SUM(CASE WHEN {VALID_SALES_CONDITION} THEN Revenue END),
          0
        ),
        2
      ) AS valid_sales_revenue

    FROM {QUERY_TABLE}
    """
    return _fetch_one_dict(conn, sql)


def group_by_country(
    conn: duckdb.DuckDBPyConnection,
    limit: int = 10,
) -> dict[str, Any]:
    """按国家统计有效销售额，按销售额降序。"""
    n = _normalize_limit(limit)

    sql = f"""
    SELECT
      Country,
      COUNT(*) AS transaction_count,
      COUNT(DISTINCT InvoiceNo) AS order_count,
      ROUND(SUM(Revenue), 2) AS revenue
    FROM {QUERY_TABLE}
    WHERE {VALID_SALES_CONDITION}
    GROUP BY Country
    ORDER BY 4 DESC
    LIMIT {n}
    """
    return _fetch(conn, sql)

def group_by_month(
    conn: duckdb.DuckDBPyConnection,
    limit: int = 1000,
) -> dict[str, Any]:
    """按月份统计有效销售额，按时间升序。"""
    n = _normalize_limit(limit)

    sql = f"""
    SELECT
      strftime(InvoiceDate, '%Y-%m') AS month,
      COUNT(*) AS transaction_count,
      COUNT(DISTINCT InvoiceNo) AS order_count,
      ROUND(SUM(Revenue), 2) AS revenue
    FROM {QUERY_TABLE}
    WHERE {VALID_SALES_CONDITION}
    GROUP BY 1
    ORDER BY 1
    LIMIT {n}
    """
    return _fetch(conn, sql)


def top_products(
    conn: duckdb.DuckDBPyConnection,
    limit: int = 10,
) -> dict[str, Any]:
    """按有效销售额统计 Top 商品。"""
    n = _normalize_limit(limit)

    sql = f"""
    SELECT
      StockCode,
      MAX(Description) AS description,
      COUNT(*) AS transaction_count,
      COUNT(DISTINCT InvoiceNo) AS order_count,
      ROUND(SUM(Revenue), 2) AS revenue
    FROM {QUERY_TABLE}
    WHERE {VALID_SALES_CONDITION}
    GROUP BY StockCode
    ORDER BY 5 DESC
    LIMIT {n}
    """
    return _fetch(conn, sql)


def detect_anomalies(
    conn: duckdb.DuckDBPyConnection,
    limit: int = 10,
) -> dict[str, Any]:
    """规则式异常检测。

    检测四类异常：
    1. 取消单：is_cancelled = TRUE
    2. 退货记录：is_return = TRUE
    3. 无效单价：is_invalid_price = TRUE
    4. 负收入：Revenue < 0
    注意：
    - 四类异常是规则命中标记，不是互斥分类。
    - 同一条记录可能同时命中多类，因此 summary 中的数字不能直接相加。
    返回：
    - summary：每类异常命中数
    - samples：每类异常的前 N 条样本
    """
    n = _normalize_limit(limit, maximum=100)

    summary_sql = f"""
    SELECT
      SUM(CASE WHEN is_cancelled THEN 1 ELSE 0 END) AS cancelled,
      SUM(CASE WHEN is_return THEN 1 ELSE 0 END) AS returns,
      SUM(CASE WHEN is_invalid_price THEN 1 ELSE 0 END) AS invalid_price,
      SUM(CASE WHEN NOT has_customer THEN 1 ELSE 0 END) AS missing_customer,
      SUM(CASE WHEN Revenue < 0 THEN 1 ELSE 0 END) AS negative_revenue
    FROM {QUERY_TABLE}
    """
    summary = _fetch_one_dict(conn, summary_sql)

    sample_columns = """
      InvoiceNo, StockCode, Description, Quantity,
      UnitPrice, CustomerID, Country, Revenue
    """

    sample_specs = {
        "cancelled": "is_cancelled",
        "returns": "is_return",
        "invalid_price": "is_invalid_price",
        "missing_customer": "NOT has_customer",
        "negative_revenue": "Revenue < 0",
    }

    samples: dict[str, list[dict[str, Any]]] = {}
    for name, condition in sample_specs.items():
        sql = f"""
        SELECT {sample_columns}
        FROM {QUERY_TABLE}
        WHERE {condition}
        ORDER BY InvoiceDate DESC
        LIMIT {n}
        """
        samples[name] = _records(_fetch(conn, sql))

    return {
        "summary": summary,
        "samples": samples,
    }
