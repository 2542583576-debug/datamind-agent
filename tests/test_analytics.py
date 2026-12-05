"""T2.3 统计与异常检测测试：用 T1.2 生成的真实库验证。"""
from pathlib import Path

import pytest

from src.analytics import (
    dataset_overview,
    detect_anomalies,
    group_by_country,
    group_by_month,
    top_products,
)
from src.exceptions import DataValidationError
from src.query_engine import read_only_connection


DB = Path("data/retail.duckdb")


def test_dataset_overview_real_numbers():
    with read_only_connection(DB) as conn:
        overview = dataset_overview(conn)

    assert overview["row_count"] == 1_067_371
    assert overview["cancelled_count"] == 19_494
    assert overview["return_count"] == 22_950
    assert overview["invalid_price_count"] == 6_207
    assert overview["missing_customer_count"] == 243_007

    assert overview["invoice_count"] > 0
    assert overview["customer_count"] > 0
    assert overview["product_count"] > 0
    assert overview["country_count"] > 0
    assert overview["valid_order_count"] > 0
    assert overview["valid_sales_revenue"] > 0


def test_group_by_country_shape_and_order():
    with read_only_connection(DB) as conn:
        result = group_by_country(conn, limit=5)

    assert result["row_count"] == 5
    assert result["columns"] == [
        "Country",
        "transaction_count",
        "order_count",
        "revenue",
    ]

    revenues = [row[3] for row in result["rows"]]
    assert revenues == sorted(revenues, reverse=True)


def test_group_by_month_shape_and_order():
    with read_only_connection(DB) as conn:
        result = group_by_month(conn, limit=30)

    assert result["row_count"] > 0
    assert result["columns"][0] == "month"

    months = [row[0] for row in result["rows"]]
    assert months == sorted(months)
    assert all(len(month) == 7 for month in months)


def test_top_products_shape_and_limit():
    with read_only_connection(DB) as conn:
        result = top_products(conn, limit=7)

    assert result["row_count"] == 7
    assert "StockCode" in result["columns"]
    assert "description" in result["columns"]
    assert "revenue" in result["columns"]


def test_detect_anomalies_summary_and_samples():
    with read_only_connection(DB) as conn:
        result = detect_anomalies(conn, limit=3)

    summary = result["summary"]
    assert summary["cancelled"] == 19_494
    assert summary["returns"] == 22_950
    assert summary["invalid_price"] == 6_207
    assert summary["negative_revenue"] > 0

    assert len(result["samples"]["cancelled"]) == 3
    assert len(result["samples"]["returns"]) == 3
    assert len(result["samples"]["invalid_price"]) == 3
    assert len(result["samples"]["negative_revenue"]) == 3


def test_limit_validation_and_clamp():
    with read_only_connection(DB) as conn:
        with pytest.raises(DataValidationError):
            group_by_country(conn, limit=0)

        result = group_by_country(conn, limit=999_999)

    assert result["row_count"] <= 1000

def test_group_by_month_default_does_not_truncate_to_24():
    with read_only_connection(DB) as conn:
        result = group_by_month(conn)

    assert result["row_count"] > 24
