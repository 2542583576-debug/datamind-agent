"""数据字典：Online Retail II 数据集的字段定义与来源元信息。

这个文件是整个项目对"数据长什么样"的单一真相来源。
清洗脚本、审计脚本、Agent 的数据字典提示词都从这里取，避免各处硬编码不一致。
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class ColumnSpec:
    name: str        # 规范名（清洗后使用）
    raw_name: str    # 原始文件中的列名
    dtype: str
    meaning: str
    nullable: bool

RAW_COLUMNS = (
    ColumnSpec("InvoiceNo",   "Invoice",      "str",      "发票编号；以 C 开头表示取消单", False),
    ColumnSpec("StockCode",   "StockCode",    "str",      "商品编码", False),
    ColumnSpec("Description", "Description",  "str",      "商品描述", True),
    ColumnSpec("Quantity",    "Quantity",     "int",      "购买数量；负数表示退货", False),
    ColumnSpec("InvoiceDate", "InvoiceDate",  "datetime", "发票时间", False),
    ColumnSpec("UnitPrice",   "Price",        "float",    "单价；0 或负数通常为异常", False),
    ColumnSpec("CustomerID",  "Customer ID",  "str",      "客户编号；原始数据中大量缺失", True),
    ColumnSpec("Country",     "Country",      "str",      "客户所在国家", False),
)

RAW_HEADER = tuple(spec.raw_name for spec in RAW_COLUMNS)

SOURCE_INFO: dict[str, str] = {
    "name": "Online Retail II",
    "provider": "UCI Machine Learning Repository",
    "dataset_id": "502",
    "url": "https://archive.ics.uci.edu/dataset/502/online+retail+ii",
    "license": "CC BY 4.0",
    "doi": "10.24432/C5CG6D",
}
QUERY_TABLE = "transactions"

DERIVED_COLUMNS = (
    "is_cancelled", "is_return", "is_invalid_price", "has_customer", "Revenue",
)
