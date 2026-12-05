# Holdout 盲测人工复核

- 盲测日期：2026-12-05
- seed：20261205
- 报告：reports/holdout_20261205_214148.md
- JSON 报告：reports/holdout_20261205_214148.json
- 结果：23/33
- 核对人：颜婉羚
- 核对日期：2026-12-05
- 结论：旧 holdout 已消费，不用于调参；后续修复基于 dev / validation，并用新 seed 复测。

## 1. 冻结文件哈希

以下文件保持原样，不作为调参目标：

| 文件 | SHA256 |
|---|---|
| tests/data/holdout/holdout_cases.jsonl | F1B93EEE0F23A150E71F39E724946FAB1DF33AB947E37932F0B0CF0A7B1BBF38 |
| tests/data/holdout/holdout_manifest.json | 4E062EA5EBEB727DEB182F581EA3CC346FBA6DFF67C25787C572118705F3133B |
| reports/holdout_20261205_214148.json | 43AB3EB16DF0294E542FA418FF7AC79886E805429D64DB4B91381A5C110650F7 |
| reports/holdout_20261205_214148.md | 06D1FE86E1174AB66D4CA76E672EE1B9ED57D1856BD1D6F41177B9CF05A8E0CE |

说明：manifest 中记录的 cases_sha256 为用例文本规范哈希；上表为文件级 SHA256，两者用途不同。

## 2. 失败项人工结论

| case_id | 人工结论 | 处理 |
|---|---|---|
| h_intent_003 | 意图边界案例；期望 query，实际 stats 但工具正确 | 修高置信 query 规则 |
| h_intent_004 | 产品缺陷：货品排行误选 top_countries | 修工具选择 |
| h_sql_001 | 产品缺陷：最高 4 个国家未解析 limit=4 | 修 limit 解析 |
| h_sql_003 | 产品缺陷：按月份统计走 overview | 修 chart 规则 |
| h_sql_004 | 用例生成错误：要求前 64 国家，但数据只有 43 国家 | 只在新 holdout 修 expected |
| h_stats_002 | 产品缺陷：有效订单口径错误 | 提高置信 stats 规则 |
| h_stats_003 | 产品缺陷：各种异常未走 anomaly_overview | 提高置信 anomaly 规则 |
| h_stats_004 | 产品缺陷：数量统计误选 top_countries | 修 stats 工具选择 |
| h_tool_001 | 产品缺陷：同 h_sql_001 | 修 limit 解析 |
| h_tool_003 | 产品缺陷：同 h_sql_003 | 修月度工具选择 |

## 3. 标注错误统计

- 发现标注错误数：1
- 标注错误 case：h_sql_004
- 处理方式：不修改旧 holdout；在 holdout_v2 生成器中统一用真值 row_count 约束期望行数。
