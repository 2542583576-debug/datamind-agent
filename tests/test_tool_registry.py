"""P1：动态工具选择与口径一致性测试。"""
from src.analytics import VALID_SALES_CONDITION
from src.sql_guard import validate_select
from src.tool_registry import get_tool, select_tool


def test_country_question_selects_top_countries():
    tool = select_tool("query", "查询各国家销售额前5")

    assert tool is not None
    assert tool.name == "top_countries"
    assert "LIMIT 5" in tool.sql_builder("查询各国家销售额前5")


def test_stats_question_selects_overview():
    tool = select_tool("stats", "总销售额是多少")

    assert tool is not None
    assert tool.name == "overview"


def test_generic_query_falls_back_to_llm_sql():
    assert select_tool("query", "查询交易数据") is None


def test_tool_sql_uses_valid_sales_condition_and_passes_guard():
    tool = get_tool("monthly_revenue")
    assert tool is not None

    sql = tool.sql_builder("按月展示销售额趋势")
    assert VALID_SALES_CONDITION in sql
    assert "LIMIT 1000" in validate_select(sql)

def test_monthly_sql_is_not_truncated_to_24():
    sql = get_tool("monthly_revenue").sql_builder("按月展示销售额趋势")

    assert "LIMIT 24" not in sql
    assert "LIMIT 1000" in sql


def test_large_rank_limit_is_not_mistaken_for_product_code():
    question = "查询各国家销售额前99999"
    tool = select_tool("query", question)

    assert tool is not None
    assert tool.name == "top_countries"
    assert "LIMIT 1000" in tool.sql_builder(question)


def test_product_code_before_rank_still_selects_top_products():
    question = "查询22423商品销售排行前10"
    tool = select_tool("query", question)

    assert tool is not None
    assert tool.name == "top_products"
    assert "LIMIT 10" in tool.sql_builder(question)


def test_limit_from_highest_n_pattern():
    question = "列出营收贡献最高的4个国家"
    tool = select_tool("query", question)

    assert tool is not None
    assert tool.name == "top_countries"
    assert "LIMIT 4" in tool.sql_builder(question)


def test_goods_rank_selects_top_products():
    tool = select_tool("query", "哪个货品的营业额排在前面")

    assert tool is not None
    assert tool.name == "top_products"


def test_count_question_selects_overview():
    tool = select_tool(
        "stats",
        "国家共有多少个、客户共有多少个、商品共有多少个",
    )

    assert tool is not None
    assert tool.name == "overview"


def test_monthly_stats_selects_monthly_revenue():
    tool = select_tool("chart", "按月份统计营业收入")

    assert tool is not None
    assert tool.name == "monthly_revenue"
