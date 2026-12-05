"""独立真值计算模块。

硬规则：
1. 本文件禁止 import src.*。
2. 本文件不得复用 Agent 的 analytics.py / tool_registry.py / graph.py。
3. 标准答案只来自 DuckDB 独立 SQL 或 pandas 独立重算。
"""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import duckdb

DB_PATH = Path(os.getenv("DB_PATH", "data/retail.duckdb"))
RAW_XLSX = Path(os.getenv("RAW_DATA_DIR", "data/raw")) / "online_retail_II.xlsx"

QUERY_TABLE = "transactions"
RAW_TABLE = "raw_transactions"

VALID_SALES = """
NOT (InvoiceNo LIKE 'C%')
AND Quantity >= 0
AND UnitPrice > 0
AND (Quantity * UnitPrice) IS NOT NULL
"""

RAW_TO_CANONICAL = {
    "Invoice": "InvoiceNo",
    "StockCode": "StockCode",
    "Description": "Description",
    "Quantity": "Quantity",
    "InvoiceDate": "InvoiceDate",
    "Price": "UnitPrice",
    "Customer ID": "CustomerID",
    "Country": "Country",
}


def _resolve(path: Path) -> Path:
    return path if path.is_absolute() else Path.cwd() / path


def open_db() -> duckdb.DuckDBPyConnection:
    db = _resolve(DB_PATH)
    if not db.exists():
        raise FileNotFoundError(f"数据库不存在：{db}")
    return duckdb.connect(str(db), read_only=True)


def fetch(sql: str, params: list[Any] | None = None) -> dict[str, Any]:
    conn = open_db()
    try:
        result = conn.execute(sql, params or [])
        columns = [item[0] for item in result.description]
        rows = result.fetchall()
        return {
            "columns": columns,
            "rows": rows,
            "row_count": len(rows),
        }
    finally:
        conn.close()


def _limit(limit: int, *, maximum: int = 1000) -> int:
    value = int(limit)
    if value < 1:
        raise ValueError("limit 必须 >= 1")
    return min(value, maximum)


def ref_dataset_overview() -> dict[str, Any]:
    """独立计算经营总览真值。"""
    sql = f"""
    SELECT
      COUNT(*) AS row_count,
      COUNT(DISTINCT InvoiceNo) AS invoice_count,
      COUNT(DISTINCT CustomerID) AS customer_count,
      COUNT(DISTINCT StockCode) AS product_count,
      COUNT(DISTINCT Country) AS country_count,
      MIN(InvoiceDate) AS min_invoice_date,
      MAX(InvoiceDate) AS max_invoice_date,

      SUM(CASE WHEN InvoiceNo LIKE 'C%' THEN 1 ELSE 0 END) AS cancelled_count,
      SUM(CASE WHEN Quantity < 0 THEN 1 ELSE 0 END) AS return_count,
      SUM(CASE WHEN UnitPrice <= 0 THEN 1 ELSE 0 END) AS invalid_price_count,
      SUM(CASE WHEN CustomerID IS NULL OR trim(CustomerID) = '' THEN 1 ELSE 0 END)
        AS missing_customer_count,

      ROUND(
        COALESCE(SUM(CASE WHEN UnitPrice > 0 THEN Quantity * UnitPrice END), 0),
        2
      ) AS net_revenue,

      COUNT(DISTINCT CASE WHEN {VALID_SALES} THEN InvoiceNo END) AS valid_order_count,

      ROUND(
        COALESCE(SUM(CASE WHEN {VALID_SALES} THEN Quantity * UnitPrice END), 0),
        2
      ) AS valid_sales_revenue

    FROM {QUERY_TABLE}
    """
    payload = fetch(sql)
    if payload["row_count"] != 1:
        raise ValueError("ref_dataset_overview 应返回 1 行")
    return dict(zip(payload["columns"], payload["rows"][0]))


def ref_top_countries(limit: int = 5) -> dict[str, Any]:
    """独立计算国家销售额排行真值。"""
    sql = f"""
    SELECT
      Country,
      COUNT(*) AS transaction_count,
      COUNT(DISTINCT InvoiceNo) AS order_count,
      ROUND(SUM(Quantity * UnitPrice), 2) AS revenue
    FROM {QUERY_TABLE}
    WHERE {VALID_SALES}
    GROUP BY Country
    ORDER BY revenue DESC, Country ASC
    LIMIT ?
    """
    return fetch(sql, [_limit(limit)])


def ref_top_products(limit: int = 5) -> dict[str, Any]:
    """独立计算商品销售额排行真值。"""
    sql = f"""
    SELECT
      StockCode,
      MAX(Description) AS description,
      COUNT(*) AS transaction_count,
      COUNT(DISTINCT InvoiceNo) AS order_count,
      ROUND(SUM(Quantity * UnitPrice), 2) AS revenue
    FROM {QUERY_TABLE}
    WHERE {VALID_SALES}
    GROUP BY StockCode
    ORDER BY revenue DESC, StockCode ASC
    LIMIT ?
    """
    return fetch(sql, [_limit(limit)])


def ref_monthly_revenue(limit: int = 1000) -> dict[str, Any]:
    """独立计算月度销售额趋势真值。"""
    sql = f"""
    SELECT
      strftime(InvoiceDate, '%Y-%m') AS month,
      COUNT(*) AS transaction_count,
      COUNT(DISTINCT InvoiceNo) AS order_count,
      ROUND(SUM(Quantity * UnitPrice), 2) AS revenue
    FROM {QUERY_TABLE}
    WHERE {VALID_SALES}
    GROUP BY 1
    ORDER BY 1
    LIMIT ?
    """
    return fetch(sql, [_limit(limit)])


def ref_anomaly_summary() -> dict[str, Any]:
    """独立计算异常规则命中数。"""
    sql = f"""
    SELECT
      SUM(CASE WHEN InvoiceNo LIKE 'C%' THEN 1 ELSE 0 END) AS cancelled,
      SUM(CASE WHEN Quantity < 0 THEN 1 ELSE 0 END) AS returns,
      SUM(CASE WHEN UnitPrice <= 0 THEN 1 ELSE 0 END) AS invalid_price,
      SUM(CASE WHEN CustomerID IS NULL OR trim(CustomerID) = '' THEN 1 ELSE 0 END)
        AS missing_customer,
      SUM(CASE WHEN UnitPrice > 0 AND Quantity * UnitPrice < 0 THEN 1 ELSE 0 END)
        AS negative_revenue
    FROM {QUERY_TABLE}
    """
    payload = fetch(sql)
    if payload["row_count"] != 1:
        raise ValueError("ref_anomaly_summary 应返回 1 行")
    return dict(zip(payload["columns"], payload["rows"][0]))


def ref_cleaning_checks() -> dict[str, Any]:
    """从原始 xlsx 独立重算清洗口径，并与 DuckDB 结果对照。"""
    import pandas as pd

    xlsx = _resolve(RAW_XLSX)
    if not xlsx.exists():
        raise FileNotFoundError(f"原始 xlsx 不存在：{xlsx}")

    expected_header = tuple(RAW_TO_CANONICAL.keys())
    frames: list[pd.DataFrame] = []

    book = pd.ExcelFile(xlsx, engine="calamine")
    for sheet in book.sheet_names:
        frame = pd.read_excel(book, sheet_name=sheet, engine="calamine")
        if tuple(frame.columns) != expected_header:
            raise ValueError(f"sheet {sheet} 表头异常：{tuple(frame.columns)}")
        frames.append(frame.rename(columns=RAW_TO_CANONICAL))

    raw = pd.concat(frames, ignore_index=True)

    raw_expected = {
        "raw_rows": int(len(raw)),
        "cancelled": int(raw["InvoiceNo"].astype(str).str.startswith("C").sum()),
        "returns": int((raw["Quantity"] < 0).sum()),
        "invalid_price": int((raw["UnitPrice"] <= 0).sum()),
        "missing_customer": int(raw["CustomerID"].isna().sum()),
    }

    db_payload = fetch(f"""
    SELECT
      COUNT(*) AS clean_rows,
      SUM(CASE WHEN is_cancelled THEN 1 ELSE 0 END) AS cancelled,
      SUM(CASE WHEN is_return THEN 1 ELSE 0 END) AS returns,
      SUM(CASE WHEN is_invalid_price THEN 1 ELSE 0 END) AS invalid_price,
      SUM(CASE WHEN NOT has_customer THEN 1 ELSE 0 END) AS missing_customer,
      MAX(
        ABS(
          COALESCE(Revenue, 0)
          - COALESCE(CASE WHEN UnitPrice > 0 THEN Quantity * UnitPrice END, 0)
        )
      ) AS revenue_max_abs_error
    FROM {QUERY_TABLE}
    """)
    db = dict(zip(db_payload["columns"], db_payload["rows"][0]))

    return {
        "raw_expected": raw_expected,
        "db_actual": db,
        "row_count_match": raw_expected["raw_rows"] == db["clean_rows"],
        "cancelled_match": raw_expected["cancelled"] == db["cancelled"],
        "returns_match": raw_expected["returns"] == db["returns"],
        "invalid_price_match": raw_expected["invalid_price"] == db["invalid_price"],
        "missing_customer_match": raw_expected["missing_customer"] == db["missing_customer"],
        "revenue_error_ok": float(db["revenue_max_abs_error"] or 0) <= 0.01,
    }


def _smoke() -> None:
    print(json.dumps({
        "overview": ref_dataset_overview(),
        "top_countries_3": ref_top_countries(3),
        "anomaly_summary": ref_anomaly_summary(),
    }, ensure_ascii=False, indent=2, default=str))


if __name__ == "__main__":
    _smoke()
