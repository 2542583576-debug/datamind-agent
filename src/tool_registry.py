"""P1：确定性工具注册表。"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Callable

from src.analytics import VALID_SALES_CONDITION
from src.schema import QUERY_TABLE


@dataclass(frozen=True)
class ToolSpec:
    name: str
    intent: str
    description: str
    sql_builder: Callable[[str], str]


def _extract_limit(question: str, default: int = 5, maximum: int = 1000) -> int:
    """从中文/英文排行问法中提取安全 LIMIT。"""
    q = question.strip().lower()
    patterns = (
        r"(?:前|top\s*)(\d+)",
        r"(?:最高|最多|贡献最高|排名|排行)[^0-9]{0,10}(\d+)\s*个",
        r"(\d+)\s*个\s*(?:国家|商品|货品|产品)",
    )
    for pattern in patterns:
        match = re.search(pattern, q)
        if match:
            return max(1, min(int(match.group(1)), maximum))
    return max(1, min(default, maximum))


def _overview_sql(question: str) -> str:
    return (
        "SELECT COUNT(*) AS row_count, "
        "COUNT(DISTINCT InvoiceNo) AS invoice_count, "
        "COUNT(DISTINCT CASE WHEN has_customer THEN CustomerID END) AS customer_count, "
        "COUNT(DISTINCT StockCode) AS product_count, "
        "COUNT(DISTINCT Country) AS country_count, "
        "MIN(InvoiceDate) AS min_invoice_date, "
        "MAX(InvoiceDate) AS max_invoice_date, "
        "ROUND(COALESCE(SUM(Revenue), 0), 2) AS net_revenue, "
        "COUNT(DISTINCT CASE WHEN "
        f"{VALID_SALES_CONDITION} THEN InvoiceNo END) AS valid_order_count, "
        f"ROUND(COALESCE(SUM(CASE WHEN {VALID_SALES_CONDITION} THEN Revenue END), 0), 2) "
        "AS valid_sales_revenue "
        f"FROM {QUERY_TABLE}"
    )


def _top_countries_sql(question: str) -> str:
    n = _extract_limit(question)
    return (
        "SELECT Country, "
        "COUNT(*) AS transaction_count, "
        "ROUND(SUM(Revenue), 2) AS revenue "
        f"FROM {QUERY_TABLE} "
        f"WHERE {VALID_SALES_CONDITION} "
        "GROUP BY Country "
        "ORDER BY 3 DESC "
        f"LIMIT {n}"
    )


def _top_products_sql(question: str) -> str:
    n = _extract_limit(question)
    return (
        "SELECT StockCode, "
        "ROUND(SUM(Revenue), 2) AS revenue "
        f"FROM {QUERY_TABLE} "
        f"WHERE {VALID_SALES_CONDITION} "
        "GROUP BY StockCode "
        "ORDER BY 2 DESC "
        f"LIMIT {n}"
    )


def _monthly_revenue_sql(question: str) -> str:
    return (
        "SELECT strftime(InvoiceDate, '%Y-%m') AS month, "
        "ROUND(SUM(Revenue), 2) AS revenue "
        f"FROM {QUERY_TABLE} "
        f"WHERE {VALID_SALES_CONDITION} "
        "GROUP BY 1 "
        "ORDER BY 1 "
        "LIMIT 1000"
    )


def _anomaly_overview_sql(question: str) -> str:
    return (
        "SELECT is_cancelled, is_return, is_invalid_price, has_customer, "
        "COUNT(*) AS n "
        f"FROM {QUERY_TABLE} "
        "GROUP BY is_cancelled, is_return, is_invalid_price, has_customer "
        "ORDER BY n DESC "
        "LIMIT 10"
    )


TOOLS: dict[str, ToolSpec] = {
    spec.name: spec
    for spec in (
        ToolSpec("overview", "stats", "经营总览", _overview_sql),
        ToolSpec("top_countries", "query", "国家销售额排行", _top_countries_sql),
        ToolSpec("top_products", "query", "商品销售额排行", _top_products_sql),
        ToolSpec("monthly_revenue", "chart", "按月销售额趋势", _monthly_revenue_sql),
        ToolSpec("anomaly_overview", "anomaly", "异常分布概览", _anomaly_overview_sql),
    )
}


def get_tool(name: str) -> ToolSpec | None:
    return TOOLS.get(name)


def select_tool(intent: str, question: str) -> ToolSpec | None:
    q = question.strip().lower()

    if intent == "stats":
        compact = q.replace(" ", "")
        count_words = (
            "国家数", "客户数", "商品数", "货品数",
            "国家共有多少", "客户共有多少", "商品共有多少",
            "货品共有多少", "产品共有多少",
            "多少个国家", "多少客户", "多少商品", "多少货品",
            "国家数量", "客户数量", "商品数量", "货品数量",
        )
        if any(w in compact for w in count_words):
            return TOOLS["overview"]
        if "国家" in q or "country" in q:
            return TOOLS["top_countries"]
        return TOOLS["overview"]

    if intent == "chart":
        compact = q.replace(" ", "")
        rank_words = (
            "各国家", "国家排行", "国家排名",
            "商品", "货品", "商品排行", "商品销售排行",
        )
        if any(w in compact for w in rank_words) and re.search(r"(?:前|top\s*)\d+|排行|排名", compact):
            if any(w in compact for w in ("商品", "产品", "货品")):
                return get_tool("top_products")
            return get_tool("top_countries")
        return get_tool("monthly_revenue")

    if intent == "anomaly":
        return TOOLS["anomaly_overview"]

    if intent == "query":
        # “前99999”中的数字是排行上限，不是商品编码；先剥离排行数量再匹配。
        q_without_rank_limit = re.sub(r"(?:前|top\s*)\d+", " ", q)
        # 中文字符在 Python 正则里是 word 字符，不能用 \b 做商品编码边界。
        has_product_code = bool(
            re.search(r"(?<![0-9a-zA-Z])\d{4,6}[a-z]?(?![0-9a-zA-Z])", q_without_rank_limit)
        )
        has_rank = any(w in q for w in (
            "前", "top", "排行", "排名", "销售额", "营业额",
            "收入", "营收", "排在前面", "最高", "最多",
        ))

        if has_product_code and has_rank:
            return TOOLS["top_products"]
        if any(w in q for w in ("商品", "产品", "货品", "stock", "product")):
            return TOOLS["top_products"]
        if "国家" in q or "country" in q:
            return TOOLS["top_countries"]
        if has_rank:
            return TOOLS["top_countries"]
    return None
