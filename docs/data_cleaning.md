# DataMind 清洗报告

> 由 scripts/clean_data.py 自动生成；数字全部来自 DuckDB 查询，禁止手改。

## 1. 数据来源

- 数据集：Online Retail II（UCI Machine Learning Repository，id=502）
- DOI：10.24432/C5CG6D；许可：CC BY 4.0
- 原始文件：data\raw\online_retail_II.xlsx
- SHA256：bcbe73b35f5b7babf197fb0cb983a11f5d9ff929078d4aa53d171b1f2df2e980

## 2. 行数

- 清洗前 raw_transactions：**1,067,371**
- 清洗后 transactions：**1,067,371**（只加列，不删行）

## 3. 规则命中

- 取消单（InvoiceNo 以 C 开头）：**19,494**
- 负数 Quantity：**22,950**
- 单价 ≤ 0：**6,207**
- CustomerID 缺失：**243,007**

## 4. 交叉表

| is_cancelled | is_return | is_invalid_price | has_customer | 行数 |
| --- | --- | --- | --- | ---: |
| False | False | False | True | 805549 |
| False | False | False | False | 236121 |
| True | True | False | True | 18744 |
| False | True | True | False | 3457 |
| False | False | True | False | 2679 |
| True | True | False | False | 749 |
| False | False | True | True | 71 |
| True | False | False | False | 1 |

- 数据库：data\retail.duckdb
