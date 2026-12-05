"""T2.1 SQL 安全校验器：把 LLM 生成的 SQL 限制在只读单表范围。"""
from __future__ import annotations

import sqlglot
from sqlglot import exp
from sqlglot.errors import ParseError, TokenError

from src.exceptions import DataValidationError
from src.schema import DERIVED_COLUMNS, QUERY_TABLE, RAW_COLUMNS

ALLOWED_COLUMNS = frozenset({s.name for s in RAW_COLUMNS} | set(DERIVED_COLUMNS))

# 出现这些节点 = 写操作 / 多表 / 结构嵌套，一律拒绝
_FORBIDDEN_NAMES = (
    "Insert", "Update", "Delete", "Create", "Drop", "Alter", "Merge",
    "TruncateTable", "Command", "Copy", "Attach", "Pragma", "Union", "Except",
    "Intersect", "With", "CTE", "Join", "Subquery", "Values",
    "TableFunction", "Lateral",
)
_FORBIDDEN_TYPES = tuple(
    cls for n in _FORBIDDEN_NAMES
    if isinstance(cls := getattr(exp, n, None), type)
)

# 函数白名单：只允许确定性、无外部副作用的 SQL 函数。
# 名称统一去掉下划线并转小写，与 _func_name() 保持一致。
_ALLOWED_FUNCS = frozenset({
    # 聚合
    "count", "sum", "avg", "min", "max", "median", "stddev", "variance",
    # 数学与取整
    "round", "floor", "ceil", "abs", "greatest", "least",
    # 空值与类型转换
    "coalesce", "ifnull", "nullif", "cast", "trycast",
    # 时间
    "strftime", "timetostr", "strptime", "strptotime",
    "datetrunc", "year", "month", "day",
    # 字符串
    "lower", "upper", "length", "substr", "substring", "trim",
    # 逻辑与条件（sqlglot 会把它们也视为 Func 节点）
    "and", "or", "not", "xor",
    "case", "if", "in", "between",
    "like", "ilike", "rlike",
})


def _func_name(node: exp.Func) -> str:
    if isinstance(node, exp.Anonymous):
        return str(node.this).lower().replace("_", "")
    return type(node).__name__.lower().replace("_", "")



def _enforce_limit(tree: exp.Select, max_rows: int) -> None:
    limit = tree.args.get("limit")
    if limit is None:
        tree.set("limit", exp.Limit(expression=exp.Literal.number(max_rows)))
        return
    expr = limit.args.get("expression")
    if not isinstance(expr, exp.Literal) or not str(expr.this).isdigit():
        raise DataValidationError("LIMIT 必须是正整数")
    n = int(expr.this)
    if n < 1:
        raise DataValidationError("LIMIT 必须 >= 1")
    if n > max_rows:
        tree.set("limit", exp.Limit(expression=exp.Literal.number(max_rows)))


def validate_select(sql: str, max_rows: int = 1000) -> str:
    """校验 SQL，返回规范化后的安全 SQL（带强制 LIMIT）。"""
    if not isinstance(sql, str) or not sql.strip():
        raise DataValidationError("SQL 不能为空")

    try:
        statements = sqlglot.parse(sql, read="duckdb")
    except (ParseError, TokenError) as exc:
        raise DataValidationError(f"SQL 解析失败：{exc}") from exc
    if len(statements) != 1 or statements[0] is None:
        raise DataValidationError("只允许一条 SQL 语句")

    tree = statements[0]
    if not isinstance(tree, exp.Select):
        raise DataValidationError(f"只允许 SELECT，实际为 {type(tree).__name__}")

    for node in tree.walk():
        if isinstance(node, _FORBIDDEN_TYPES):
            raise DataValidationError(f"禁止的 SQL 结构：{type(node).__name__}")

    tables = list(tree.find_all(exp.Table))
    if len(tables) != 1:
        raise DataValidationError(f"只允许单表，实际引用 {len(tables)} 个表")
    table = tables[0]
    if (table.name or "").lower() != QUERY_TABLE:
        raise DataValidationError(f"禁止访问表 {table.name!r}")
    if table.args.get("db") or table.args.get("catalog"):
        raise DataValidationError("禁止跨库访问")

    for projection in tree.expressions:
        if isinstance(projection, exp.Star):
            raise DataValidationError("禁止 SELECT *，请显式列出字段")

    # SELECT 里定义的别名（如 SUM(Revenue) AS revenue）可用于 ORDER BY/GROUP BY
    # 别名不引入新数据访问，加入允许集合是安全的
    aliases = {node.alias for node in tree.find_all(exp.Alias) if node.alias}
    allowed_refs = ALLOWED_COLUMNS | aliases
    for col in tree.find_all(exp.Column):
        if col.name not in allowed_refs:
            raise DataValidationError(f"禁止访问字段 {col.name!r}")
        q = col.args.get("table")
        if q and q.lower() != QUERY_TABLE:
            raise DataValidationError("禁止跨表字段引用")

    for node in tree.find_all(exp.Func):
        name = _func_name(node)
        if name not in _ALLOWED_FUNCS:
            raise DataValidationError(f"未授权的函数：{name}")


    _enforce_limit(tree, max_rows)
    # 剥掉注释：AST 校验已完成，输出里不需要保留注释。
    # 带 DROP 字样的块注释虽不执行，但会污染日志和下游判断。
    return tree.sql(dialect="duckdb", comments=False)

