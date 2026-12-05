"""核验下载的数据是否与 UCI 官方一致。"""
from datetime import datetime
from pathlib import Path
from openpyxl import load_workbook

EXPECTED_COLUMNS = (
    "Invoice", "StockCode", "Description", "Quantity",
    "InvoiceDate", "Price", "Customer ID", "Country",
)
EXPECTED_MIN_DATE = datetime(2009, 12, 1)
EXPECTED_MAX_DATE = datetime(2011, 12, 10)
def verify_sheet(ws) -> dict:
    rows = ws.iter_rows(values_only=True)
    header = tuple(next(rows))          # 第一行是表头
    n = 0
    min_date = max_date = None
    for row in rows:
        if all(v is None for v in row):  # 跳过全空行
            continue
        n += 1
        d = row[4]                       # InvoiceDate 是第 5 列
        if isinstance(d, datetime):
            min_date = d if min_date is None else min(min_date, d)
            max_date = d if max_date is None else max(max_date, d)
    return {
        "sheet": ws.title,
        "rows": n,
        "columns_ok": header == EXPECTED_COLUMNS,
        "date_ok": (min_date is not None and max_date is not None
                    and EXPECTED_MIN_DATE <= min_date <= EXPECTED_MAX_DATE
                    and EXPECTED_MIN_DATE <= max_date <= EXPECTED_MAX_DATE),
        "date_range": (min_date, max_date),
    }
def main() -> None:
    path = Path("data/raw/online_retail_II.xlsx")
    if not path.exists():
        raise SystemExit(f"文件不存在：{path}")
    wb = load_workbook(path, read_only=True, data_only=True)
    for ws in wb.worksheets:
        r = verify_sheet(ws)
        print(f"[{r['sheet']}] 行数={r['rows']:,} "
              f"字段={'OK' if r['columns_ok'] else '不符'} "
              f"时间={'OK' if r['date_ok'] else '不符'} "
              f"{r['date_range'][0]} ~ {r['date_range'][1]}")
    wb.close()

if __name__ == "__main__":
    main()
