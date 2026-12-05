"""T2.4：确定性图表 spec 生成器。

设计原则：
1. LLM 不写图表代码，只能选择图表类型和字段。
2. 本模块只消费 T2.2 / T2.3 已经算好的结构化结果。
3. 不重新计算任何数值，只做字段校验、行数限制和 spec 组装。
4. 输出是纯 dict，后续 Streamlit / Plotly 只负责渲染。
"""
from __future__ import annotations

from typing import Any

from src.exceptions import DataValidationError


ALLOWED_CHART_TYPES = frozenset({"bar", "line"})


def _normalize_limit(limit: int, *, maximum: int = 1000) -> int:
    """把图表数据量限制规范成正整数，并做上限钳制。"""
    try:
        n = int(limit)
    except (TypeError, ValueError) as exc:
        raise DataValidationError("limit 必须是整数") from exc

    if n < 1:
        raise DataValidationError("limit 必须 >= 1")

    return min(n, maximum)


def _is_number(value: Any) -> bool:
    """判断 y 轴字段是否为数值；bool 不算数值。"""
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _validate_payload(
    payload: dict[str, Any],
    x: str,
    y: str,
) -> tuple[list[str], list[Any]]:
    """校验输入结果集是否合法，并确认 x/y 字段存在。"""
    if not isinstance(payload, dict):
        raise DataValidationError("图表输入必须是 dict")

    required_keys = ("columns", "rows", "row_count")
    for key in required_keys:
        if key not in payload:
            raise DataValidationError(f"图表输入缺少字段：{key}")

    columns = payload["columns"]
    rows = payload["rows"]
    row_count = payload["row_count"]

    if not isinstance(columns, list) or not all(isinstance(c, str) for c in columns):
        raise DataValidationError("columns 必须是字符串列表")

    if not isinstance(rows, list):
        raise DataValidationError("rows 必须是列表")

    if not isinstance(row_count, int) or isinstance(row_count, bool):
        raise DataValidationError("row_count 必须是整数")

    if row_count != len(rows):
        raise DataValidationError("row_count 与 rows 实际行数不一致")

    if not isinstance(x, str) or not x.strip():
        raise DataValidationError("x 字段名不能为空")

    if not isinstance(y, str) or not y.strip():
        raise DataValidationError("y 字段名不能为空")

    if x not in columns:
        raise DataValidationError(f"x 字段不存在：{x!r}")

    if y not in columns:
        raise DataValidationError(f"y 字段不存在：{y!r}")

    width = len(columns)
    for i, row in enumerate(rows):
        if not isinstance(row, (list, tuple)):
            raise DataValidationError(f"第 {i} 行不是 list/tuple")
        if len(row) != width:
            raise DataValidationError(f"第 {i} 行宽度与 columns 不一致")

    return columns, rows


def build_spec_from_result(
    payload: dict[str, Any],
    *,
    chart_type: str,
    x: str,
    y: str,
    title: str | None = None,
    limit: int = 1000,
) -> dict[str, Any]:
    """根据确定性结果集生成图表 spec。

    chart_type 只允许：
    - bar：柱状图
    - line：折线图
    """
    normalized_type = str(chart_type).strip().lower()
    if normalized_type not in ALLOWED_CHART_TYPES:
        raise DataValidationError(
            f"不支持的 chart_type：{chart_type!r}；"
            f"只允许 {sorted(ALLOWED_CHART_TYPES)}"
        )

    n = _normalize_limit(limit)
    columns, rows = _validate_payload(payload, x, y)

    # 只做截取，不重新计算；保留 source_row_count 方便追溯原始结果规模。
    limited_rows = [list(row) for row in rows[:n]]
    y_index = columns.index(y)

    for i, row in enumerate(limited_rows):
        if not _is_number(row[y_index]):
            raise DataValidationError(
                f"第 {i} 行的 y 字段 {y!r} 不是数值：{row[y_index]!r}"
            )

    final_title = title.strip() if isinstance(title, str) and title.strip() else f"{y} by {x}"

    return {
        "chart_type": normalized_type,
        "title": final_title,
        "data": {
            "columns": columns,
            "rows": limited_rows,
            "row_count": len(limited_rows),
            "source_row_count": len(rows),
        },
        "encoding": {
            "x": x,
            "y": y,
        },
        "source": "deterministic_tool",
    }


def bar_spec_from_result(
    payload: dict[str, Any],
    *,
    x: str,
    y: str,
    title: str | None = None,
    limit: int = 1000,
) -> dict[str, Any]:
    """生成柱状图 spec。"""
    return build_spec_from_result(
        payload,
        chart_type="bar",
        x=x,
        y=y,
        title=title,
        limit=limit,
    )


def line_spec_from_result(
    payload: dict[str, Any],
    *,
    x: str,
    y: str,
    title: str | None = None,
    limit: int = 1000,
) -> dict[str, Any]:
    """生成折线图 spec。"""
    return build_spec_from_result(
        payload,
        chart_type="line",
        x=x,
        y=y,
        title=title,
        limit=limit,
    )
