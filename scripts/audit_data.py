"""数据审计脚本：读取原始数据，输出可复现的审计报告。

用法：
    python scripts/audit_data.py --input data/raw/online_retail_II.xlsx

设计原则：
    1. 报告里每个数字都由脚本算出，禁止手写。
    2. 原始数据不修改，只读。
    3. 输出 Markdown 到 docs/data_audit.md，同时在控制台打印摘要。
"""

from __future__ import annotations

import argparse
import hashlib
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

from openpyxl import load_workbook

# 让脚本能 import src 下的模块（脚本在 scripts/，项目根在上一级）
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.schema import RAW_COLUMNS, RAW_HEADER, SOURCE_INFO  # noqa: E402


def sha256_of(path: Path) -> str:
    """计算文件 SHA256，用于核验下载的原始数据完整性。"""
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def audit_sheet(ws) -> dict:
    """扫描单个 sheet，统计行数、缺失、异常值等。"""
    rows = ws.iter_rows(values_only=True)
    header = tuple(next(rows))

    if header != RAW_HEADER:
        raise ValueError(f"字段顺序与预期不符：实际 {header}，预期 {RAW_HEADER}")

    # 原始列名 → 规范名索引；后面代码继续用 InvoiceNo/UnitPrice/CustomerID
    pos = {name: i for i, name in enumerate(header)}
    idx = {spec.name: pos[spec.raw_name] for spec in RAW_COLUMNS}
    n = 0
    missing = Counter()
    negative_qty = 0
    zero_or_negative_price = 0
    cancelled = 0
    min_date = None
    max_date = None
    countries = set()
    qty_min = qty_max = None
    price_min = price_max = None

    for row in rows:
        if all(v is None for v in row):
            continue
        n += 1
        for name, i in idx.items():
            if row[i] is None or (isinstance(row[i], str) and not row[i].strip()):
                missing[name] += 1

        inv = row[idx["InvoiceNo"]]
        if isinstance(inv, str) and inv.startswith("C"):
            cancelled += 1

        qty = row[idx["Quantity"]]
        if isinstance(qty, (int, float)):
            if qty < 0:
                negative_qty += 1
            qty_min = qty if qty_min is None else min(qty_min, qty)
            qty_max = qty if qty_max is None else max(qty_max, qty)

        price = row[idx["UnitPrice"]]
        if isinstance(price, (int, float)):
            if price <= 0:
                zero_or_negative_price += 1
            price_min = price if price_min is None else min(price_min, price)
            price_max = price if price_max is None else max(price_max, price)

        date = row[idx["InvoiceDate"]]
        if isinstance(date, datetime):
            min_date = date if min_date is None else min(min_date, date)
            max_date = date if max_date is None else max(max_date, date)

        country = row[idx["Country"]]
        if country:
            countries.add(country)

    return {
        "sheet": ws.title,
        "rows": n,
        "columns": len(header),
        "missing": missing,
        "negative_qty": negative_qty,
        "zero_or_negative_price": zero_or_negative_price,
        "cancelled": cancelled,
        "min_date": min_date,
        "max_date": max_date,
        "countries": len(countries),
        "country_set": countries,
        "qty_min": qty_min,
        "qty_max": qty_max,
        "price_min": price_min,
        "price_max": price_max,
    }


def write_report(path: Path, input_file: Path, stats_list: list[dict]) -> None:
    """把所有 sheet 的审计结果写成 Markdown 报告。"""
    total = sum(s["rows"] for s in stats_list)
    lines = [
        "# Online Retail II 数据审计报告",
        "",
        "> 本报告由 `scripts/audit_data.py` 自动生成，所有数字来自原始数据扫描。",
        "> 禁止手动修改本报告中的数字。",
        "",
        "## 1. 数据来源",
        "",
    ]
    for key, value in SOURCE_INFO.items():
        lines.append(f"- **{key}**：{value}")
    lines += [
        f"- **本地文件**：`{input_file.name}`",
        f"- **文件大小**：{input_file.stat().st_size:,} 字节",
        f"- **SHA256**：`{sha256_of(input_file)}`",
        f"- **审计时间**：{datetime.now().isoformat(timespec='seconds')}",
        "",
        "## 2. 数据规模",
        "",
        f"- 有效数据行合计：**{total:,}**",
        "",
        "| Sheet | 行数 | 列数 |",
        "| --- | ---: | ---: |",
    ]
    for s in stats_list:
        lines.append(f"| {s['sheet']} | {s['rows']:,} | {s['columns']} |")

    lines += ["", "## 3. 字段与缺失值", ""]
    all_countries = set().union(*(s["country_set"] for s in stats_list))
    lines += ["| 字段 | 类型 | 含义 | 缺失数 | 缺失占比 |", "| --- | --- | --- | ---: | ---: |"]
    for spec in RAW_COLUMNS:
        miss = sum(s["missing"][spec.name] for s in stats_list)
        pct = miss / total * 100 if total else 0
        lines.append(
            f"| {spec.name} | {spec.dtype} | {spec.meaning} | {miss:,} | {pct:.2f}% |"
        )

    lines += ["", "## 4. 数值分布与异常迹象", ""]
    lines += [
        f"- Quantity 范围：{min(s['qty_min'] for s in stats_list)} ~ {max(s['qty_max'] for s in stats_list)}",
        f"- 负数 Quantity（退货迹象）合计：**{sum(s['negative_qty'] for s in stats_list):,}**",
        f"- UnitPrice 范围：{min(s['price_min'] for s in stats_list)} ~ {max(s['price_max'] for s in stats_list)}",
        f"- 单价 ≤ 0 的记录合计：**{sum(s['zero_or_negative_price'] for s in stats_list):,}**",
        f"- InvoiceNo 以 C 开头（取消单）合计：**{sum(s['cancelled'] for s in stats_list):,}**",
        f"- 国家数：{len(all_countries)}",
        f"- 最早时间：{min(s['min_date'] for s in stats_list)}",
        f"- 最晚时间：{max(s['max_date'] for s in stats_list)}",
        "",
        "## 5. 清洗决策（基于以上实测数据填写）",
        "",
        "- 待数据下载完成后，根据第 4 节的实测异常量制定清洗规则。",
        "- 本节的每条规则都必须能追溯到上方的具体数字。",
        "",
    ]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="审计 Online Retail II 原始数据")
    parser.add_argument("--input", type=Path, required=True, help="原始 xlsx 文件路径")
    parser.add_argument(
        "--output",
        type=Path,
        default=PROJECT_ROOT / "docs" / "data_audit.md",
        help="审计报告输出路径",
    )
    args = parser.parse_args()

    if not args.input.exists():
        parser.error(f"输入文件不存在：{args.input}")

    wb = load_workbook(args.input, read_only=True, data_only=True)
    stats_list = []
    for ws in wb.worksheets:
        print(f"扫描 sheet: {ws.title} ...")
        stats_list.append(audit_sheet(ws))
    wb.close()

    write_report(args.output, args.input, stats_list)
    total = sum(s["rows"] for s in stats_list)
    print(f"完成：{total:,} 行，报告已写入 {args.output}")


if __name__ == "__main__":
    main()
