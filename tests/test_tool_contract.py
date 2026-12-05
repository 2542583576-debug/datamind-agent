"""T2.5：工具层返回结构契约测试。"""
from pathlib import Path

from src.analytics import (
    dataset_overview,
    detect_anomalies,
    group_by_country,
    group_by_month,
    top_products,
)
from src.chart_spec import bar_spec_from_result
from src.query_engine import read_only_connection, run_sql


DB = Path("data/retail.duckdb")
RESULT_KEYS = {"columns", "rows", "row_count"}


def assert_result_contract(payload):
    assert isinstance(payload, dict)
    assert RESULT_KEYS.issubset(payload)

    assert isinstance(payload["columns"], list)
    assert all(isinstance(c, str) for c in payload["columns"])

    assert isinstance(payload["rows"], list)
    assert isinstance(payload["row_count"], int)
    assert not isinstance(payload["row_count"], bool)
    assert payload["row_count"] == len(payload["rows"])


def test_run_sql_contract():
    with read_only_connection(DB) as conn:
        result = run_sql(
            conn,
            "SELECT Country, Revenue FROM transactions "
            "WHERE Revenue IS NOT NULL LIMIT 3",
        )

    assert_result_contract(result)
    assert result["row_count"] == 3


def test_analytics_grouped_results_contract():
    with read_only_connection(DB) as conn:
        results = [
            group_by_country(conn, limit=5),
            group_by_month(conn, limit=6),
            top_products(conn, limit=7),
        ]

    for result in results:
        assert_result_contract(result)


def test_dataset_overview_contract():
    required = {
        "row_count",
        "invoice_count",
        "customer_count",
        "product_count",
        "country_count",
        "min_invoice_date",
        "max_invoice_date",
        "cancelled_count",
        "return_count",
        "invalid_price_count",
        "missing_customer_count",
        "net_revenue",
        "valid_order_count",
        "valid_sales_revenue",
    }

    with read_only_connection(DB) as conn:
        overview = dataset_overview(conn)

    assert isinstance(overview, dict)
    assert required.issubset(overview)
    assert overview["row_count"] == 1_067_371


def test_detect_anomalies_contract():
    with read_only_connection(DB) as conn:
        result = detect_anomalies(conn, limit=2)

    assert isinstance(result, dict)
    assert {"summary", "samples"}.issubset(result)

    summary = result["summary"]
    assert {
        "cancelled",
        "returns",
        "invalid_price",
        "negative_revenue",
    }.issubset(summary)

    samples = result["samples"]
    assert {
        "cancelled",
        "returns",
        "invalid_price",
        "negative_revenue",
    }.issubset(samples)

    for rows in samples.values():
        assert isinstance(rows, list)
        assert len(rows) <= 2
        assert all(isinstance(row, dict) for row in rows)


def test_chart_spec_contract():
    with read_only_connection(DB) as conn:
        result = group_by_country(conn, limit=5)

    spec = bar_spec_from_result(
        result,
        x="Country",
        y="revenue",
        title="Top Countries",
    )

    assert isinstance(spec, dict)
    assert {
        "chart_type",
        "title",
        "data",
        "encoding",
        "source",
    }.issubset(spec)

    assert spec["chart_type"] == "bar"
    assert spec["source"] == "deterministic_tool"

    assert {
        "columns",
        "rows",
        "row_count",
        "source_row_count",
    }.issubset(spec["data"])

    assert spec["data"]["rows"] == [list(row) for row in result["rows"]]
