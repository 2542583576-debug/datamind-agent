# Online Retail II 数据审计报告

> 本报告由 `scripts/audit_data.py` 自动生成，所有数字来自原始数据扫描。
> 禁止手动修改本报告中的数字。

## 1. 数据来源

- **name**：Online Retail II
- **provider**：UCI Machine Learning Repository
- **dataset_id**：502
- **url**：https://archive.ics.uci.edu/dataset/502/online+retail+ii
- **license**：CC BY 4.0
- **doi**：10.24432/C5CG6D
- **本地文件**：`online_retail_II.xlsx`
- **文件大小**：45,622,278 字节
- **SHA256**：`bcbe73b35f5b7babf197fb0cb983a11f5d9ff929078d4aa53d171b1f2df2e980`
- **审计时间**：2026-12-03T17:00:56

## 2. 数据规模

- 有效数据行合计：**1,067,371**

| Sheet | 行数 | 列数 |
| --- | ---: | ---: |
| Year 2009-2010 | 525,461 | 8 |
| Year 2010-2011 | 541,910 | 8 |

## 3. 字段与缺失值

| 字段 | 类型 | 含义 | 缺失数 | 缺失占比 |
| --- | --- | --- | ---: | ---: |
| InvoiceNo | str | 发票编号；以 C 开头表示取消单 | 0 | 0.00% |
| StockCode | str | 商品编码 | 0 | 0.00% |
| Description | str | 商品描述 | 4,382 | 0.41% |
| Quantity | int | 购买数量；负数表示退货 | 0 | 0.00% |
| InvoiceDate | datetime | 发票时间 | 0 | 0.00% |
| UnitPrice | float | 单价；0 或负数通常为异常 | 0 | 0.00% |
| CustomerID | str | 客户编号；原始数据中大量缺失 | 243,007 | 22.77% |
| Country | str | 客户所在国家 | 0 | 0.00% |

## 4. 数值分布与异常迹象

- Quantity 范围：-80995 ~ 80995
- 负数 Quantity（退货迹象）合计：**22,950**
- UnitPrice 范围：-53594.36 ~ 38970
- 单价 ≤ 0 的记录合计：**6,207**
- InvoiceNo 以 C 开头（取消单）合计：**19,494**
- 国家数：43
- 最早时间：2009-12-01 07:45:00
- 最晚时间：2011-12-09 12:50:00

## 5. 清洗决策（基于以上实测数据填写）

- 待数据下载完成后，根据第 4 节的实测异常量制定清洗规则。
- 本节的每条规则都必须能追溯到上方的具体数字。
