"""T3.1：假模型。

这里不调用 Qwen / OpenAI。
用规则模拟 LLM 的三个职责：
1. 意图识别
2. SQL 草稿生成
3. 结果解释

目的：先把状态图和工具链路跑通，避免被真实模型输出不稳定干扰。
"""
from __future__ import annotations

from typing import Any
from src.analytics import VALID_SALES_CONDITION
from src.schema import QUERY_TABLE


def classify_question(question: str) -> tuple[str, bool, str]:
    """规则式模拟意图识别 + 可回答性判断。"""
    q = question.strip().lower()

    reject_keywords = (
        "预测", "未来", "明年", "下个月", "归因", "原因",
        "因果", "竞品", "天气", "股价", "外部数据",
    )
    if any(word in q for word in reject_keywords):
        return "reject", False, "问题超出当前数据集能力范围：本 Agent 只分析已导入的交易数据，不做预测、归因或外部信息查询。"

    if any(word in q for word in ("各国家", "按国家", "国家", "商品", "产品", "top", "前")):
        return "query", True, ""

    if any(word in q for word in ("异常", "退货", "取消", "无效价格")):
        return "anomaly", True, ""

    if any(word in q for word in ("图", "柱状", "折线", "趋势", "按月")):
        return "chart", True, ""

    if any(word in q for word in ("统计", "销售额", "收入", "revenue", "总额", "平均", "多少", "数量", "金额")):
        return "stats", True, ""

    return "query", True, ""


def generate_sql(intent: str, question: str) -> str:
    """规则式生成 SQL 草稿。

    注意：
    这里只是草稿。
    真正执行前必须经过 validate_select()。
    """
    q = question.strip().lower()

    if intent == "stats" and "国家" not in q:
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


    if intent == "anomaly":
        return (
            "SELECT is_cancelled, is_return, is_invalid_price, has_customer, "
            "COUNT(*) AS n "
            f"FROM {QUERY_TABLE} "
            "GROUP BY is_cancelled, is_return, is_invalid_price, has_customer "
            "ORDER BY n DESC "
            "LIMIT 10"
        )

    if intent == "chart" or "按月" in q or "趋势" in q:
        return (
            "SELECT strftime(InvoiceDate, '%Y-%m') AS month, "
            "ROUND(SUM(Revenue), 2) AS revenue "
            f"FROM {QUERY_TABLE} "
            f"WHERE {VALID_SALES_CONDITION} "
            "GROUP BY 1 "
            "ORDER BY 1 "
            "LIMIT 1000"
        )


    return (
        "SELECT Country, ROUND(SUM(Revenue), 2) AS revenue "
        f"FROM {QUERY_TABLE} "
        f"WHERE {VALID_SALES_CONDITION} "
        "GROUP BY Country "
        "ORDER BY 2 DESC "
        "LIMIT 5"
    )



def _fmt(value: Any) -> str:
    if value is None:
        return "空"
    return str(value)


def explain(state: dict[str, Any]) -> str:
    """根据确定性结果生成解释。

    原则：
    不在 LLM 里重新计算数字。
    数字只来自 query_result / computed。
    """
    intent = state.get("intent")
    query_result = state.get("query_result")

    if not query_result:
        return "当前没有可解释的确定性查询结果。"

    columns = query_result["columns"]
    rows = query_result["rows"]
    row_count = query_result["row_count"]

    if row_count == 0:
        return "查询成功，但没有匹配的数据。"

    first = dict(zip(columns, rows[0]))

    if intent == "stats":
        return (
            f"统计完成。数据行数：{_fmt(first.get('row_count'))}；"
            f"净收入：{_fmt(first.get('net_revenue'))}。"
        )

    if intent == "anomaly":
        return (
            f"异常检测完成，共返回 {row_count} 组规则统计结果。"
            f"第一组：取消单={_fmt(first.get('is_cancelled'))}，"
            f"退货={_fmt(first.get('is_return'))}，"
            f"无效价格={_fmt(first.get('is_invalid_price'))}，"
            f"有客户={_fmt(first.get('has_customer'))}，"
            f"行数={_fmt(first.get('n'))}。"
        )

    first_col = columns[0]
    second_col = columns[1] if len(columns) > 1 else None

    if second_col:
        return (
            f"查询完成，共返回 {row_count} 行。"
            f"排名第一的 {first_col} 是 {_fmt(first.get(first_col))}，"
            f"{second_col} 为 {_fmt(first.get(second_col))}。"
        )

    return f"查询完成，共返回 {row_count} 行。"
