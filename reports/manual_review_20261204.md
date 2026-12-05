# 人工抽样核对记录

- 核对日期：2026-12-04
- 核对人：颜婉羚
- 核对方式：独立 DuckDB 只读 SQL 复算，脚本 `scripts/manual_recheck.py`
- 数据来源：`data/retail.duckdb`（只读连接）
- 对照对象：`tests/data/acceptance/acceptance_cases.jsonl` 中的 `truth` 字段
- 抽样规模：5 条数值类用例（满足“数值类用例最少 5 条”要求）
- 判定标准：数值容差 0.01，字符串精确匹配

| case_id | 比对字段 | 结果 |
| --- | --- | --- |
| acc_sql_001 | 前 5 行 Country / transaction_count / order_count / revenue | PASS |
| acc_sql_005 | 全部 43 行，同上字段 | PASS |
| acc_sql_003 | 前 5 行 StockCode / description / transaction_count / order_count / revenue | PASS |
| acc_sql_004 | 25 个月 month / transaction_count / order_count / revenue | PASS |
| acc_stats_001 | row_count / net_revenue / valid_sales_revenue | PASS |

发现标注错误数：0

结论：验收集真值与独立 DuckDB 复算完全一致，无需修改验收集或冻结报告。
