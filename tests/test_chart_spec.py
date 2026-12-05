"""T2.4 图表 spec 生成器测试。"""
from pathlib import Path

import pytest

from src.analytics import group_by_country
from src.chart_spec import (
    bar_spec_from_result,
    build_spec_from_result,
    line_spec_from_result,
)
from src.exceptions import DataValidationError
from src.query_engine import read_only_connection


DB = Path("data/retail.duckdb")


def _sample_payload() -> dict:
    """合成结果集：结构必须与 T2.2 / T2.3 返回值一致。"""
    return {
        "columns": ["Country", "transaction_count", "revenue"],
        "rows": [
            ("UK", 10, 123.45),
            ("USA", 5, 50.0),
            ("Germany", 3, 0.0),
        ],
        "row_count": 3,
    }


def test_bar_spec_from_result():
    spec = bar_spec_from_result(
        _sample_payload(),
        x="Country",
        y="revenue",
        title="国家销售额",
    )

    assert spec["chart_type"] == "bar"
    assert spec["title"] == "国家销售额"
    assert spec["source"] == "deterministic_tool"
    assert spec["encoding"] == {"x": "Country", "y": "revenue"}

    assert spec["data"]["columns"] == ["Country", "transaction_count", "revenue"]
    assert spec["data"]["rows"] == [
        ["UK", 10, 123.45],
        ["USA", 5, 50.0],
        ["Germany", 3, 0.0],
    ]
    assert spec["data"]["row_count"] == 3
    assert spec["data"]["source_row_count"] == 3


def test_line_spec_from_result():
    payload = {
        "columns": ["month", "revenue"],
        "rows": [
            ("2010-12", 100.0),
            ("2011-01", 200.5),
        ],
        "row_count": 2,
    }

    spec = line_spec_from_result(payload, x="month", y="revenue")

    assert spec["chart_type"] == "line"
    assert spec["title"] == "revenue by month"
    assert spec["encoding"] == {"x": "month", "y": "revenue"}
    assert spec["data"]["row_count"] == 2


def test_invalid_field_is_rejected():
    with pytest.raises(DataValidationError):
        bar_spec_from_result(
            _sample_payload(),
            x="NotExist",
            y="revenue",
        )

    with pytest.raises(DataValidationError):
        bar_spec_from_result(
            _sample_payload(),
            x="Country",
            y="NotExist",
        )


def test_invalid_chart_type_is_rejected():
    with pytest.raises(DataValidationError):
        build_spec_from_result(
            _sample_payload(),
            chart_type="scatter",
            x="Country",
            y="revenue",
        )


def test_non_numeric_y_is_rejected():
    payload = {
        "columns": ["Country", "revenue"],
        "rows": [
            ("UK", "not-a-number"),
        ],
        "row_count": 1,
    }

    with pytest.raises(DataValidationError):
        bar_spec_from_result(payload, x="Country", y="revenue")


def test_limit_truncates_rows_without_recomputing():
    payload = {
        "columns": ["Country", "revenue"],
        "rows": [
            ("UK", 100.0),
            ("USA", 90.0),
            ("Germany", 80.0),
            ("France", 70.0),
        ],
        "row_count": 4,
    }

    spec = bar_spec_from_result(
        payload,
        x="Country",
        y="revenue",
        limit=2,
    )

    assert spec["data"]["rows"] == [
        ["UK", 100.0],
        ["USA", 90.0],
    ]
    assert spec["data"]["row_count"] == 2
    assert spec["data"]["source_row_count"] == 4


def test_row_count_mismatch_is_rejected():
    payload = {
        "columns": ["Country", "revenue"],
        "rows": [("UK", 100.0)],
        "row_count": 999,
    }

    with pytest.raises(DataValidationError):
        bar_spec_from_result(payload, x="Country", y="revenue")


def test_bar_spec_with_real_country_result():
    with read_only_connection(DB) as conn:
        result = group_by_country(conn, limit=5)

    spec = bar_spec_from_result(
        result,
        x="Country",
        y="revenue",
        title="Top 5 Countries by Revenue",
    )

    assert spec["chart_type"] == "bar"
    assert spec["data"]["row_count"] == 5
    assert spec["data"]["source_row_count"] == 5
    assert spec["encoding"] == {"x": "Country", "y": "revenue"}
