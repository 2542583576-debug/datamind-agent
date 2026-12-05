"""人工抽样核对：独立 SQL 复算 5 条数值类用例。只读，不写文件。"""
import json
from pathlib import Path
import duckdb

ROOT = Path(__file__).resolve().parent.parent
con = duckdb.connect(str(ROOT / "data" / "retail.duckdb"), read_only=True)
V = "NOT (InvoiceNo LIKE 'C%') AND Quantity >= 0 AND UnitPrice > 0 AND (Quantity * UnitPrice) IS NOT NULL"
IDS = {"acc_sql_001", "acc_sql_003", "acc_sql_004", "acc_sql_005", "acc_stats_001"}

truth = {}
for line in (ROOT / "tests/data/acceptance/acceptance_cases.jsonl").read_text(encoding="utf-8").splitlines():
    if line.strip():
        c = json.loads(line)
        if c["id"] in IDS:
            truth[c["id"]] = c

def run(sql):
    r = con.execute(sql)
    return [d[0] for d in r.description], r.fetchall()

def close(a, b):
    return abs(float(a) - float(b)) <= 0.01 if isinstance(a, (int, float)) and isinstance(b, (int, float)) else a == b

def show(cid, issues, detail=""):
    print(f"[{'PASS' if not issues else 'FAIL'}] {cid} {detail}")
    for x in issues[:8]:
        print("       ->", x)

def cmp_rows(cid, cols, rows, detail):
    t = truth[cid]["truth"]
    issues = []
    if len(rows) != len(t["rows"]):
        issues.append(f"行数 {len(rows)} != {len(t['rows'])}")
    for i, er in enumerate(t["rows"][:len(rows)]):
        em, am = dict(zip(t["columns"], er)), dict(zip(cols, rows[i]))
        for k, v in em.items():
            if k not in am:
                issues.append(f"row{i} 缺列 {k}")
            elif not close(am[k], v):
                issues.append(f"row{i}.{k} 真值={v} 复算={am[k]}")
    show(cid, issues, detail)

def cmp_vals(cid, cols, rows):
    c = truth[cid]
    tv, am = c["truth"]["value"], dict(zip(cols, rows[0]))
    issues = []
    for f in c["expected"]["compare_fields"]:
        if f not in am or not close(am[f], tv[f]):
            issues.append(f"{f} 真值={tv[f]} 复算={am[f]}")
    show(cid, issues, "(row_count/net_revenue/valid_sales_revenue)")

cols, rows = run(f"""SELECT Country, COUNT(*) AS transaction_count, COUNT(DISTINCT InvoiceNo) AS order_count, ROUND(SUM(Quantity*UnitPrice),2) AS revenue FROM transactions WHERE {V} GROUP BY Country ORDER BY revenue DESC, Country ASC LIMIT 1000""")
cmp_rows("acc_sql_001", cols, rows[:5], "前5行")
cmp_rows("acc_sql_005", cols, rows, "全部43行")

cols, rows = run(f"""SELECT StockCode, MAX(Description) AS description, COUNT(*) AS transaction_count, COUNT(DISTINCT InvoiceNo) AS order_count, ROUND(SUM(Quantity*UnitPrice),2) AS revenue FROM transactions WHERE {V} GROUP BY StockCode ORDER BY revenue DESC, StockCode ASC LIMIT 5""")
cmp_rows("acc_sql_003", cols, rows, "前5行")

cols, rows = run(f"""SELECT strftime(InvoiceDate,'%Y-%m') AS month, COUNT(*) AS transaction_count, COUNT(DISTINCT InvoiceNo) AS order_count, ROUND(SUM(Quantity*UnitPrice),2) AS revenue FROM transactions WHERE {V} GROUP BY 1 ORDER BY 1 LIMIT 1000""")
cmp_rows("acc_sql_004", cols, rows, "全部月份")

cols, rows = run(f"""SELECT COUNT(*) AS row_count, ROUND(COALESCE(SUM(CASE WHEN UnitPrice>0 THEN Quantity*UnitPrice END),0),2) AS net_revenue, COUNT(DISTINCT CASE WHEN {V} THEN InvoiceNo END) AS valid_order_count, ROUND(COALESCE(SUM(CASE WHEN {V} THEN Quantity*UnitPrice END),0),2) AS valid_sales_revenue FROM transactions""")
cmp_vals("acc_stats_001", cols, rows)
con.close()
