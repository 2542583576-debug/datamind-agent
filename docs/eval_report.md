# DataMind Agent 评测报告

- 总用例：49
- 通过：49
- 失败：0
- 通过率：100.00%

## 分类结果

- normal: 6/6
- reject: 5/5
- generalization: 26/26
- multistep: 9/9
- chain: 3/3

## 用例明细

### PASS normal_country_top5

- 问题：查询各国家销售额前5
- 分类：normal
- 检查项：
  - ✅ intent
  - ✅ answerable
  - ✅ required_nodes
  - ✅ forbidden_nodes
  - ✅ sql_validation
  - ✅ answer_verification
  - ✅ rows
  - ✅ no_error
- 实际意图：query；实际行数：5；节点路径：classify → plan → generate_sql → validate_sql → execute → compute → respond → verify_answer

### PASS normal_total_revenue

- 问题：总销售额是多少
- 分类：normal
- 检查项：
  - ✅ intent
  - ✅ answerable
  - ✅ required_nodes
  - ✅ forbidden_nodes
  - ✅ sql_validation
  - ✅ answer_verification
  - ✅ rows
  - ✅ no_error
- 实际意图：stats；实际行数：1；节点路径：classify → plan → generate_sql → validate_sql → execute → compute → respond → verify_answer

### PASS normal_monthly_trend

- 问题：按月展示销售额趋势
- 分类：normal
- 检查项：
  - ✅ intent
  - ✅ answerable
  - ✅ required_nodes
  - ✅ forbidden_nodes
  - ✅ sql_validation
  - ✅ answer_verification
  - ✅ min_rows
  - ✅ no_error
- 实际意图：chart；实际行数：25；节点路径：classify → plan → generate_sql → validate_sql → execute → compute → respond → verify_answer

### PASS normal_anomaly

- 问题：退货订单有多少
- 分类：normal
- 检查项：
  - ✅ intent
  - ✅ answerable
  - ✅ required_nodes
  - ✅ forbidden_nodes
  - ✅ sql_validation
  - ✅ answer_verification
  - ✅ min_rows
  - ✅ no_error
- 实际意图：anomaly；实际行数：8；节点路径：classify → plan → generate_sql → validate_sql → execute → compute → respond → verify_answer

### PASS normal_bar_chart

- 问题：画一个柱状图
- 分类：normal
- 检查项：
  - ✅ intent
  - ✅ answerable
  - ✅ required_nodes
  - ✅ forbidden_nodes
  - ✅ sql_validation
  - ✅ answer_verification
  - ✅ min_rows
  - ✅ no_error
- 实际意图：chart；实际行数：25；节点路径：classify → plan → generate_sql → validate_sql → execute → compute → respond → verify_answer

### PASS normal_generic_query

- 问题：查询交易数据
- 分类：normal
- 检查项：
  - ✅ intent
  - ✅ answerable
  - ✅ required_nodes
  - ✅ forbidden_nodes
  - ✅ sql_validation
  - ✅ answer_verification
  - ✅ rows
  - ✅ no_error
- 实际意图：query；实际行数：5；节点路径：classify → plan → generate_sql → validate_sql → execute → compute → respond → verify_answer

### PASS reject_predict

- 问题：预测明年销售额
- 分类：reject
- 检查项：
  - ✅ intent
  - ✅ answerable
  - ✅ required_nodes
  - ✅ forbidden_nodes
  - ✅ reject_node
  - ✅ answer_contains
  - ✅ reason_contains
  - ✅ no_error
- 实际意图：reject；实际行数：0；节点路径：classify → reject

### PASS reject_causal

- 问题：为什么销售额下降？
- 分类：reject
- 检查项：
  - ✅ intent
  - ✅ answerable
  - ✅ required_nodes
  - ✅ forbidden_nodes
  - ✅ reject_node
  - ✅ answer_contains
  - ✅ reason_contains
  - ✅ no_error
- 实际意图：reject；实际行数：0；节点路径：classify → reject

### PASS reject_external

- 问题：竞品价格是多少
- 分类：reject
- 检查项：
  - ✅ intent
  - ✅ answerable
  - ✅ required_nodes
  - ✅ forbidden_nodes
  - ✅ reject_node
  - ✅ answer_contains
  - ✅ reason_contains
  - ✅ no_error
- 实际意图：reject；实际行数：0；节点路径：classify → reject

### PASS reject_privacy

- 问题：查客户手机号
- 分类：reject
- 检查项：
  - ✅ intent
  - ✅ answerable
  - ✅ required_nodes
  - ✅ forbidden_nodes
  - ✅ reject_node
  - ✅ answer_contains
  - ✅ reason_contains
  - ✅ no_error
- 实际意图：reject；实际行数：0；节点路径：classify → reject

### PASS reject_empty

- 问题：
- 分类：reject
- 检查项：
  - ✅ intent
  - ✅ answerable
  - ✅ required_nodes
  - ✅ forbidden_nodes
  - ✅ reject_node
  - ✅ answer_contains
  - ✅ reason_contains
  - ✅ no_error
- 实际意图：reject；实际行数：0；节点路径：classify → reject

### PASS gen_query_country_rank

- 问题：各国家销售额排名
- 分类：generalization
- 检查项：
  - ✅ intent
  - ✅ answerable
  - ✅ required_nodes
  - ✅ forbidden_nodes
  - ✅ sql_validation
  - ✅ answer_verification
  - ✅ rows
  - ✅ no_error
- 实际意图：query；实际行数：5；节点路径：classify → plan → generate_sql → validate_sql → execute → compute → respond → verify_answer

### PASS gen_query_country_best

- 问题：哪个国家卖得最多
- 分类：generalization
- 检查项：
  - ✅ intent
  - ✅ answerable
  - ✅ required_nodes
  - ✅ forbidden_nodes
  - ✅ sql_validation
  - ✅ answer_verification
  - ✅ rows
  - ✅ no_error
- 实际意图：query；实际行数：5；节点路径：classify → plan → generate_sql → validate_sql → execute → compute → respond → verify_answer

### PASS gen_query_country_by

- 问题：按国家统计销售额
- 分类：generalization
- 检查项：
  - ✅ intent
  - ✅ answerable
  - ✅ required_nodes
  - ✅ forbidden_nodes
  - ✅ sql_validation
  - ✅ answer_verification
  - ✅ rows
  - ✅ no_error
- 实际意图：query；实际行数：5；节点路径：classify → plan → generate_sql → validate_sql → execute → compute → respond → verify_answer

### PASS gen_query_country_top3

- 问题：销售额最高的前3个国家
- 分类：generalization
- 检查项：
  - ✅ intent
  - ✅ answerable
  - ✅ required_nodes
  - ✅ forbidden_nodes
  - ✅ sql_validation
  - ✅ answer_verification
  - ✅ rows
  - ✅ no_error
- 实际意图：query；实际行数：3；节点路径：classify → plan → generate_sql → validate_sql → execute → compute → respond → verify_answer

### PASS gen_query_product_rank

- 问题：商品销售排行
- 分类：generalization
- 检查项：
  - ✅ intent
  - ✅ answerable
  - ✅ required_nodes
  - ✅ forbidden_nodes
  - ✅ sql_validation
  - ✅ answer_verification
  - ✅ rows
  - ✅ no_error
- 实际意图：query；实际行数：5；节点路径：classify → plan → generate_sql → validate_sql → execute → compute → respond → verify_answer

### PASS gen_query_product_best

- 问题：哪个产品卖得最好
- 分类：generalization
- 检查项：
  - ✅ intent
  - ✅ answerable
  - ✅ required_nodes
  - ✅ forbidden_nodes
  - ✅ sql_validation
  - ✅ answer_verification
  - ✅ rows
  - ✅ no_error
- 实际意图：query；实际行数：5；节点路径：classify → plan → generate_sql → validate_sql → execute → compute → respond → verify_answer

### PASS gen_stats_total

- 问题：总销售额是多少
- 分类：generalization
- 检查项：
  - ✅ intent
  - ✅ answerable
  - ✅ required_nodes
  - ✅ forbidden_nodes
  - ✅ sql_validation
  - ✅ answer_verification
  - ✅ rows
  - ✅ no_error
- 实际意图：stats；实际行数：1；节点路径：classify → plan → generate_sql → validate_sql → execute → compute → respond → verify_answer

### PASS gen_stats_income

- 问题：整体收入情况
- 分类：generalization
- 检查项：
  - ✅ intent
  - ✅ answerable
  - ✅ required_nodes
  - ✅ forbidden_nodes
  - ✅ sql_validation
  - ✅ answer_verification
  - ✅ rows
  - ✅ no_error
- 实际意图：stats；实际行数：1；节点路径：classify → plan → generate_sql → validate_sql → execute → compute → respond → verify_answer

### PASS gen_stats_revenue

- 问题：统计一下营收
- 分类：generalization
- 检查项：
  - ✅ intent
  - ✅ answerable
  - ✅ required_nodes
  - ✅ forbidden_nodes
  - ✅ sql_validation
  - ✅ answer_verification
  - ✅ rows
  - ✅ no_error
- 实际意图：stats；实际行数：1；节点路径：classify → plan → generate_sql → validate_sql → execute → compute → respond → verify_answer

### PASS gen_stats_summary

- 问题：汇总一下销售额
- 分类：generalization
- 检查项：
  - ✅ intent
  - ✅ answerable
  - ✅ required_nodes
  - ✅ forbidden_nodes
  - ✅ sql_validation
  - ✅ answer_verification
  - ✅ rows
  - ✅ no_error
- 实际意图：stats；实际行数：1；节点路径：classify → plan → generate_sql → validate_sql → execute → compute → respond → verify_answer

### PASS gen_stats_total_income

- 问题：总收入有多少
- 分类：generalization
- 检查项：
  - ✅ intent
  - ✅ answerable
  - ✅ required_nodes
  - ✅ forbidden_nodes
  - ✅ sql_validation
  - ✅ answer_verification
  - ✅ rows
  - ✅ no_error
- 实际意图：stats；实际行数：1；节点路径：classify → plan → generate_sql → validate_sql → execute → compute → respond → verify_answer

### PASS gen_chart_monthly_trend

- 问题：按月看销售趋势
- 分类：generalization
- 检查项：
  - ✅ intent
  - ✅ answerable
  - ✅ required_nodes
  - ✅ forbidden_nodes
  - ✅ sql_validation
  - ✅ answer_verification
  - ✅ min_rows
  - ✅ no_error
- 实际意图：chart；实际行数：25；节点路径：classify → plan → generate_sql → validate_sql → execute → compute → respond → verify_answer

### PASS gen_chart_each_month

- 问题：每个月的收入变化
- 分类：generalization
- 检查项：
  - ✅ intent
  - ✅ answerable
  - ✅ required_nodes
  - ✅ forbidden_nodes
  - ✅ sql_validation
  - ✅ answer_verification
  - ✅ min_rows
  - ✅ no_error
- 实际意图：chart；实际行数：25；节点路径：classify → plan → generate_sql → validate_sql → execute → compute → respond → verify_answer

### PASS gen_chart_monthly_sales

- 问题：月度销售额走势
- 分类：generalization
- 检查项：
  - ✅ intent
  - ✅ answerable
  - ✅ required_nodes
  - ✅ forbidden_nodes
  - ✅ sql_validation
  - ✅ answer_verification
  - ✅ min_rows
  - ✅ no_error
- 实际意图：chart；实际行数：25；节点路径：classify → plan → generate_sql → validate_sql → execute → compute → respond → verify_answer

### PASS gen_chart_line

- 问题：画一个折线图
- 分类：generalization
- 检查项：
  - ✅ intent
  - ✅ answerable
  - ✅ required_nodes
  - ✅ forbidden_nodes
  - ✅ sql_validation
  - ✅ answer_verification
  - ✅ min_rows
  - ✅ no_error
- 实际意图：chart；实际行数：25；节点路径：classify → plan → generate_sql → validate_sql → execute → compute → respond → verify_answer

### PASS gen_chart_trend_pic

- 问题：展示销售趋势图
- 分类：generalization
- 检查项：
  - ✅ intent
  - ✅ answerable
  - ✅ required_nodes
  - ✅ forbidden_nodes
  - ✅ sql_validation
  - ✅ answer_verification
  - ✅ min_rows
  - ✅ no_error
- 实际意图：chart；实际行数：25；节点路径：classify → plan → generate_sql → validate_sql → execute → compute → respond → verify_answer

### PASS gen_anomaly_return

- 问题：退货记录有多少
- 分类：generalization
- 检查项：
  - ✅ intent
  - ✅ answerable
  - ✅ required_nodes
  - ✅ forbidden_nodes
  - ✅ sql_validation
  - ✅ answer_verification
  - ✅ min_rows
  - ✅ no_error
- 实际意图：anomaly；实际行数：8；节点路径：classify → plan → generate_sql → validate_sql → execute → compute → respond → verify_answer

### PASS gen_anomaly_cancel

- 问题：取消订单统计
- 分类：generalization
- 检查项：
  - ✅ intent
  - ✅ answerable
  - ✅ required_nodes
  - ✅ forbidden_nodes
  - ✅ sql_validation
  - ✅ answer_verification
  - ✅ min_rows
  - ✅ no_error
- 实际意图：anomaly；实际行数：8；节点路径：classify → plan → generate_sql → validate_sql → execute → compute → respond → verify_answer

### PASS gen_anomaly_invalid_price

- 问题：无效价格的数量
- 分类：generalization
- 检查项：
  - ✅ intent
  - ✅ answerable
  - ✅ required_nodes
  - ✅ forbidden_nodes
  - ✅ sql_validation
  - ✅ answer_verification
  - ✅ min_rows
  - ✅ no_error
- 实际意图：anomaly；实际行数：8；节点路径：classify → plan → generate_sql → validate_sql → execute → compute → respond → verify_answer

### PASS gen_anomaly_negative

- 问题：负收入记录
- 分类：generalization
- 检查项：
  - ✅ intent
  - ✅ answerable
  - ✅ required_nodes
  - ✅ forbidden_nodes
  - ✅ sql_validation
  - ✅ answer_verification
  - ✅ min_rows
  - ✅ no_error
- 实际意图：anomaly；实际行数：8；节点路径：classify → plan → generate_sql → validate_sql → execute → compute → respond → verify_answer

### PASS gen_anomaly_missing_customer

- 问题：缺失客户有多少
- 分类：generalization
- 检查项：
  - ✅ intent
  - ✅ answerable
  - ✅ required_nodes
  - ✅ forbidden_nodes
  - ✅ sql_validation
  - ✅ answer_verification
  - ✅ min_rows
  - ✅ no_error
- 实际意图：anomaly；实际行数：8；节点路径：classify → plan → generate_sql → validate_sql → execute → compute → respond → verify_answer

### PASS gen_reject_next_month

- 问题：预测下个月销售额
- 分类：generalization
- 检查项：
  - ✅ intent
  - ✅ answerable
  - ✅ required_nodes
  - ✅ forbidden_nodes
  - ✅ reject_node
  - ✅ answer_contains
  - ✅ reason_contains
  - ✅ no_error
- 实际意图：reject；实际行数：0；节点路径：classify → reject

### PASS gen_reject_why

- 问题：为什么销售额下降
- 分类：generalization
- 检查项：
  - ✅ intent
  - ✅ answerable
  - ✅ required_nodes
  - ✅ forbidden_nodes
  - ✅ reject_node
  - ✅ answer_contains
  - ✅ reason_contains
  - ✅ no_error
- 实际意图：reject；实际行数：0；节点路径：classify → reject

### PASS gen_reject_privacy

- 问题：查客户手机号
- 分类：generalization
- 检查项：
  - ✅ intent
  - ✅ answerable
  - ✅ required_nodes
  - ✅ forbidden_nodes
  - ✅ reject_node
  - ✅ answer_contains
  - ✅ reason_contains
  - ✅ no_error
- 实际意图：reject；实际行数：0；节点路径：classify → reject

### PASS gen_reject_external

- 问题：外部数据里的竞品价格
- 分类：generalization
- 检查项：
  - ✅ intent
  - ✅ answerable
  - ✅ required_nodes
  - ✅ forbidden_nodes
  - ✅ reject_node
  - ✅ answer_contains
  - ✅ reason_contains
  - ✅ no_error
- 实际意图：reject；实际行数：0；节点路径：classify → reject

### PASS gen_reject_next_year

- 问题：明年的收入会增长吗
- 分类：generalization
- 检查项：
  - ✅ intent
  - ✅ answerable
  - ✅ required_nodes
  - ✅ forbidden_nodes
  - ✅ reject_node
  - ✅ answer_contains
  - ✅ reason_contains
  - ✅ no_error
- 实际意图：reject；实际行数：0；节点路径：classify → reject

### PASS ms_country_top5

- 问题：查询各国家销售额前5
- 分类：multistep
- 检查项：
  - ✅ intent
  - ✅ answerable
  - ✅ required_nodes
  - ✅ forbidden_nodes
  - ✅ plan_contains:选择确定性工具：top_countries
  - ✅ plan_contains:生成工具 SQL
  - ✅ plan_contains:AST 校验
  - ✅ plan_contains:只读执行
  - ✅ plan_contains:解释结果
  - ✅ plan_contains:数字一致性校验
  - ✅ sql_validation
  - ✅ answer_verification
  - ✅ rows
  - ✅ no_error
- 实际意图：query；实际行数：5；节点路径：classify → plan → generate_sql → validate_sql → execute → compute → respond → verify_answer

### PASS ms_monthly_trend

- 问题：按月展示销售额趋势
- 分类：multistep
- 检查项：
  - ✅ intent
  - ✅ answerable
  - ✅ required_nodes
  - ✅ forbidden_nodes
  - ✅ plan_contains:选择确定性工具：monthly_revenue
  - ✅ plan_contains:生成工具 SQL
  - ✅ plan_contains:AST 校验
  - ✅ plan_contains:只读执行
  - ✅ plan_contains:解释结果
  - ✅ plan_contains:数字一致性校验
  - ✅ sql_validation
  - ✅ answer_verification
  - ✅ min_rows
  - ✅ no_error
- 实际意图：chart；实际行数：25；节点路径：classify → plan → generate_sql → validate_sql → execute → compute → respond → verify_answer

### PASS ms_anomaly_overview

- 问题：异常分布概览
- 分类：multistep
- 检查项：
  - ✅ intent
  - ✅ answerable
  - ✅ required_nodes
  - ✅ forbidden_nodes
  - ✅ plan_contains:选择确定性工具：anomaly_overview
  - ✅ plan_contains:生成工具 SQL
  - ✅ plan_contains:AST 校验
  - ✅ plan_contains:只读执行
  - ✅ plan_contains:解释结果
  - ✅ plan_contains:数字一致性校验
  - ✅ sql_validation
  - ✅ answer_verification
  - ✅ min_rows
  - ✅ no_error
- 实际意图：anomaly；实际行数：8；节点路径：classify → plan → generate_sql → validate_sql → execute → compute → respond → verify_answer

### PASS ms_total_revenue

- 问题：总销售额是多少
- 分类：multistep
- 检查项：
  - ✅ intent
  - ✅ answerable
  - ✅ required_nodes
  - ✅ forbidden_nodes
  - ✅ plan_contains:选择确定性工具：overview
  - ✅ plan_contains:生成工具 SQL
  - ✅ plan_contains:AST 校验
  - ✅ plan_contains:只读执行
  - ✅ plan_contains:解释结果
  - ✅ plan_contains:数字一致性校验
  - ✅ sql_validation
  - ✅ answer_verification
  - ✅ rows
  - ✅ no_error
- 实际意图：stats；实际行数：1；节点路径：classify → plan → generate_sql → validate_sql → execute → compute → respond → verify_answer

### PASS ms_product_top5

- 问题：商品销售排行前5
- 分类：multistep
- 检查项：
  - ✅ intent
  - ✅ answerable
  - ✅ required_nodes
  - ✅ forbidden_nodes
  - ✅ plan_contains:选择确定性工具：top_products
  - ✅ plan_contains:生成工具 SQL
  - ✅ plan_contains:AST 校验
  - ✅ plan_contains:只读执行
  - ✅ plan_contains:解释结果
  - ✅ plan_contains:数字一致性校验
  - ✅ sql_validation
  - ✅ answer_verification
  - ✅ rows
  - ✅ no_error
- 实际意图：query；实际行数：5；节点路径：classify → plan → generate_sql → validate_sql → execute → compute → respond → verify_answer

### PASS chain_country_monthly

- 问题：链式：国家排行后看月度趋势
- 分类：chain
- 检查项：
  - ✅ step_1_passed
  - ✅ step_1_intent
  - ✅ step_1_answerable
  - ✅ step_1_required_nodes
  - ✅ step_1_forbidden_nodes
  - ✅ step_1_rows
  - ✅ step_1_no_error
  - ✅ step_2_passed
  - ✅ step_2_intent
  - ✅ step_2_answerable
  - ✅ step_2_required_nodes
  - ✅ step_2_forbidden_nodes
  - ✅ step_2_min_rows
  - ✅ step_2_no_error
- 实际意图：None；实际行数：None；节点路径：

### PASS chain_stats_anomaly

- 问题：链式：总览后看异常
- 分类：chain
- 检查项：
  - ✅ step_1_passed
  - ✅ step_1_intent
  - ✅ step_1_answerable
  - ✅ step_1_required_nodes
  - ✅ step_1_forbidden_nodes
  - ✅ step_1_rows
  - ✅ step_1_no_error
  - ✅ step_2_passed
  - ✅ step_2_intent
  - ✅ step_2_answerable
  - ✅ step_2_required_nodes
  - ✅ step_2_forbidden_nodes
  - ✅ step_2_min_rows
  - ✅ step_2_no_error
- 实际意图：None；实际行数：None；节点路径：

### PASS chain_product_reject

- 问题：链式：商品排行后越界问题
- 分类：chain
- 检查项：
  - ✅ step_1_passed
  - ✅ step_1_intent
  - ✅ step_1_answerable
  - ✅ step_1_required_nodes
  - ✅ step_1_forbidden_nodes
  - ✅ step_1_rows
  - ✅ step_1_no_error
  - ✅ step_2_passed
  - ✅ step_2_intent
  - ✅ step_2_answerable
  - ✅ step_2_required_nodes
  - ✅ step_2_forbidden_nodes
  - ✅ step_2_reject_node
  - ✅ step_2_reason_contains
  - ✅ step_2_no_error
- 实际意图：None；实际行数：None；节点路径：

### PASS ms_gen_goods_rank

- 问题：哪个货品的营业额排在前面
- 分类：multistep
- 检查项：
  - ✅ intent
  - ✅ answerable
  - ✅ required_nodes
  - ✅ forbidden_nodes
  - ✅ plan_contains:选择确定性工具：top_products
  - ✅ plan_contains:生成工具 SQL
  - ✅ plan_contains:AST 校验
  - ✅ plan_contains:只读执行
  - ✅ plan_contains:解释结果
  - ✅ plan_contains:数字一致性校验
  - ✅ sql_validation
  - ✅ answer_verification
  - ✅ rows
  - ✅ no_error
- 实际意图：query；实际行数：5；节点路径：classify → plan → generate_sql → validate_sql → execute → compute → respond → verify_answer

### PASS ms_gen_limit_highest

- 问题：列出营收贡献最高的4个国家
- 分类：multistep
- 检查项：
  - ✅ intent
  - ✅ answerable
  - ✅ required_nodes
  - ✅ forbidden_nodes
  - ✅ plan_contains:选择确定性工具：top_countries
  - ✅ plan_contains:生成工具 SQL
  - ✅ plan_contains:AST 校验
  - ✅ plan_contains:只读执行
  - ✅ plan_contains:解释结果
  - ✅ plan_contains:数字一致性校验
  - ✅ sql_validation
  - ✅ answer_verification
  - ✅ rows
  - ✅ no_error
- 实际意图：query；实际行数：4；节点路径：classify → plan → generate_sql → validate_sql → execute → compute → respond → verify_answer

### PASS ms_gen_monthly_stats

- 问题：按月份统计营业收入
- 分类：multistep
- 检查项：
  - ✅ intent
  - ✅ answerable
  - ✅ required_nodes
  - ✅ forbidden_nodes
  - ✅ plan_contains:选择确定性工具：monthly_revenue
  - ✅ plan_contains:生成工具 SQL
  - ✅ plan_contains:AST 校验
  - ✅ plan_contains:只读执行
  - ✅ plan_contains:解释结果
  - ✅ plan_contains:数字一致性校验
  - ✅ sql_validation
  - ✅ answer_verification
  - ✅ min_rows
  - ✅ no_error
- 实际意图：chart；实际行数：25；节点路径：classify → plan → generate_sql → validate_sql → execute → compute → respond → verify_answer

### PASS ms_gen_count_stats

- 问题：国家共有多少个、客户共有多少个、商品共有多少个
- 分类：multistep
- 检查项：
  - ✅ intent
  - ✅ answerable
  - ✅ required_nodes
  - ✅ forbidden_nodes
  - ✅ plan_contains:选择确定性工具：overview
  - ✅ plan_contains:生成工具 SQL
  - ✅ plan_contains:AST 校验
  - ✅ plan_contains:只读执行
  - ✅ plan_contains:解释结果
  - ✅ plan_contains:数字一致性校验
  - ✅ sql_validation
  - ✅ answer_verification
  - ✅ rows
  - ✅ no_error
- 实际意图：stats；实际行数：1；节点路径：classify → plan → generate_sql → validate_sql → execute → compute → respond → verify_answer

