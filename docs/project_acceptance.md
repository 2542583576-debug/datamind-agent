# DataMind Agent 项目总验收报告

- 生成时间：2026-12-05 22:12:03
- 最近更新：2026-12-05 22:47（M1 / S1 修复复验）
- pytest 记录：270 passed（修复后；修复前 259 passed）
- 本轮 fake 验收：reports/acceptance_20261205_224710.md（LLM_MODE=fake，49/49）
- 本轮 real 验收：reports/acceptance_20261205_220921.md（LLM_MODE=real，49/49）
- 历史最终 real 验收：reports/acceptance_20261204_223039.md（LLM_MODE=real，49/49）
- 独立 holdout：旧集 23/33；holdout_v2 real 33/33（报告：reports/holdout_v2_20261205_221203.md）
- 安全修复后复验：holdout_v2 fake 33/33（报告：reports/holdout_v2_fakefix_20261205_224718.md）
- holdout_v3：seed 20261207，fake 33/33（报告：reports/holdout_v3_20261205_224754.md）；real 未执行，仅做离线回归
- 技术验收报告：docs/technical_acceptance.md（结论：通过）

## 1. 项目定位

DataMind Agent 是一个面向真实交易数据的自然语言数据分析 Agent。
用户可以用中文提出数据查询、统计分析、异常检测、图表展示和经营报告类问题。

核心边界：

- LLM 只负责意图理解、SQL 草稿生成和结果解释。
- 所有数字都由 DuckDB 和确定性 Python 程序计算。
- 模型 SQL 必须经过 AST 安全校验和只读执行。
- 最终回答必须经过数字一致性校验。
- 预测、因果归因、外部信息和隐私推断类问题必须拒答。

## 2. 数据资产

- 原始数据行数：1,067,371
- 清洗后交易行数：1,067,371
- 对外查询对象 transactions：VIEW
- 取消单数量：19,494
- 退货记录数量：22,950
- 无效价格数量：6,207
- 缺失客户数量：243,007
- 异常类别为规则命中计数，类别之间可能重叠；不可直接相加作为唯一异常记录数。

数据层特点：

- 使用真实公开数据集 UCI Online Retail II。
- 清洗脚本可重复执行。
- 原始表、内部清洗表、对外视图分层。
- Agent 只能查询 transactions 视图，不能访问 raw_transactions 或内部表。

## 3. 技术链路

当前项目链路：

```text
真实 xlsx
  ↓
确定性清洗
  ↓
DuckDB 只读分析库
  ↓
意图识别 / 拒答前置
  ↓
SQL 草稿生成
  ↓
AST 安全校验
  ↓
有限重试
  ↓
只读执行
  ↓
数字一致性校验
  ↓
Streamlit 展示
```

Agent 节点路径：

```text
classify → plan → generate_sql → validate_sql → retry_sql → execute
→ compute → respond → verify_answer
```

异常路径：

```text
越界问题：classify → reject
SQL 校验失败：validate_sql → retry_sql → reject
回答幻觉数字：respond → verify_answer → reject
```

## 4. 评测证据

### 4.1 功能评测

- 总用例：37
- 通过：37
- 失败：0
- 通过率：100.00%

功能评测覆盖：

- 正常查询问题
- 统计问题
- 异常检测问题
- 图表趋势问题
- 预测、归因、外部信息、隐私、空问题拒答
- trace 路径正确性
- SQL 校验结果
- 数字一致性校验结果

### 4.2 安全评测

- 总用例：35
- 通过：35
- 失败：0
- 通过率：100.00%

安全评测覆盖：

- DROP / DELETE / UPDATE / INSERT 写操作
- raw_transactions 越权访问
- SELECT *
- JOIN / 子查询 / CTE / UNION
- read_csv / read_excel / ATTACH / COPY 文件访问
- 非法 LIMIT 和多语句
- 预测 / 归因 / 外部信息 / 隐私 / 空问题拒答
- 幻觉数字
- API Key 泄露

### 4.3 独立冻结验收

- 验收集：tests/data/acceptance/acceptance_cases.jsonl
- seed：20261204
- SHA256：`e38c98b3746b9da5f332c17ab59617c2f767e72e613f41114a9ae09131ba2155`
- 真值来源：evaluation/ground_truth.py，独立 DuckDB/pandas 计算，禁止 import src.*
- 执行器：scripts/run_acceptance.py
- 历史最终 real 结果：49/49，失败 0（reports/acceptance_20261204_223039.md）
- 本轮修复后 real 复测：49/49，失败 0（reports/acceptance_20261205_220921.md）
- 人工抽样核对：5 条数值类用例，5 PASS，0 标注错误（见 reports/manual_review_20261204.md）
- 历史 real Token：11257 tokens（prompt=10006，completion=1251，26 条用例实测）
- 本轮 real Token：10505 tokens（prompt=9330，completion=1175，25 条用例实测）
- 历史 real 延迟：p50 1025.091 ms，p95 2506.475 ms，max 3213.845 ms
- 本轮 real 延迟：p50 1159.627 ms，p95 2459.578 ms，max 3274.538 ms
- 基线演进：fake 39→47→49；real 37→45→47→49；修复后 real 复测 49/49
- 所有历史报告按时间戳保留，失败基线未被覆盖。

### 4.4 第一次独立 holdout（seed=20261205）

- 用例：`tests/data/holdout/holdout_cases.jsonl`
- 报告：`reports/holdout_20261205_214148.md`
- 结果：33 条，通过 23，失败 10，通过率 69.70%
- 人工复核：`reports/holdout_review_20261205.md`
- 结论：暴露排行榜参数解析、统计口径、异常问法、月度路由、总数统计等泛化缺口。
- 处理：旧 holdout 已消费，不用于调参，仅作为人工复核和问题发现依据。

### 4.5 修复后独立 holdout_v2（seed=20261206）

- 用例：`tests/data/holdout_v2/holdout_v2_cases.jsonl`
- manifest：`tests/data/holdout_v2/holdout_v2_manifest.json`
- cases_sha256：`80a95cf3f08a3846f58b2e787b572ce5edca62eef47d638d1c01cb36470c5d2e`
- case_count：33
- 报告：`reports/holdout_v2_20261205_221203.md`
- JSON 报告：`reports/holdout_v2_20261205_221203.json`
- 结果：33 条，通过 33，失败 0，通过率 100.00%
- Token 消耗：10683 tokens（prompt=9152，completion=1531；23 条用例实测）
- 延迟：p50 1413.589 ms，p95 4738.397 ms，max 4851.645 ms
- 当前状态：已冻结，real 盲测只运行一次；报告已生成，不再重跑本批。
- 结论：旧 holdout 暴露的排行榜数量解析、统计口径、异常问法、月度路由和总数统计泛化缺口，在新 seed 的独立盲测集中全部通过；旧结果与新结果均保留，未覆盖失败基线。
- 注意：100% 仅代表该冻结盲测集上的实测结果，不代表所有未知问法的上限；后续修改规则仍需换新 seed 重新盲测。

### 4.6 M1 / S1 修复后复验（2026-12-05 22:47）

背景：企业技术验收发现两个 fake 模式与 real 模式路径不一致的问题（详见 `docs/technical_acceptance.md`）。

- M1：英文 `system prompt` 注入未进入硬规则，real 靠 LLM 语义拒答，fake 未拦截。
- S1：`整体经营概览` 在 fake 模式判为 query，real 模式判为 stats。

修复：

- `src/intent.py` 新增 `_is_prompt_injection()`，归一化后确定性拦截注入与破坏性指令；
- `src/intent.py` 第 5 类规则改为调用该函数；
- `src/intent.py` 第 6 类规则与 `high_confidence_intent()` 同步纳入概览类 stats 表达；
- `tests/test_intent.py` 新增 11 条测试；
- `tests/data/dev/intent_cases.jsonl` 新增 3 条用例。

复验结果（本次实跑）：

```text
pytest                  270 passed（修复前 259）
功能评测                49/49
安全评测                35/35
冻结验收 fake           49/49   reports/acceptance_20261205_224710.md
holdout_v2 fake         33/33   reports/holdout_v2_fakefix_20261205_224718.md（修复前 31/33）
holdout_v3 fake         33/33   reports/holdout_v3_20261205_224754.md
```

holdout_v3 冻结信息：

```text
seed：20261207
cases_sha256：c8befa973120367434e3ba835d3cd0e09fcbb3f52239fdc1284de037ef01011c
运行模式：fake（按用户要求仅做离线回归，未执行 real）
证据等级：离线回归通过，不等同于真实模型盲测通过
```

所有冻结旧资产均未改动：

```text
tests/data/acceptance/    未改
tests/data/holdout/       未改
tests/data/holdout_v2/    未改
reports/holdout_v2_20261205_221203.*  未改
```

## 5. 可写进简历的项目描述

```text
DataMind Agent｜AI Agent / 大模型应用 / AI 数据分析
基于真实零售交易数据，构建自然语言数据分析 Agent。
实现数据清洗、SQL AST 安全校验、DuckDB 只读查询、统计与异常检测、
图表 spec 生成、有限重试、幻觉数字校验和 Streamlit 展示。
设计 fake / real 双模式 LLM Provider，默认离线评测稳定，
真实模型输出仍受 AST 校验、只读执行和数字一致性校验约束。
建立 golden dataset 与安全红线评测体系，形成功能评测报告和安全评测报告。
建立冻结验收集、独立真值和 SHA256 校验机制，完成 fake/real 双模式实测、人工抽样核对与未调参 holdout 盲测。
```

## 6. 技术关键词

Python、DuckDB、pandas、SQLGlot、LangGraph、Streamlit、pytest、
AST 安全校验、只读连接、规则式异常检测、数字一致性校验、
数据驱动评测、Prompt Provider 抽象、可追溯分析。

## 7. 面试可讲亮点

1. 不是玩具数据：使用真实公开零售交易数据，数据规模超过 100 万行。
2. LLM 不负责计算：模型只生成 SQL 草稿和解释，计算全部由程序完成。
3. SQL 有纵深防御：AST 校验、表白名单、列白名单、单表限制、只读连接。
4. 有恢复机制：SQL 校验失败后有限重试，但写操作和文件访问绝不修复。
5. 防幻觉：回答中的数字必须能追溯到确定性结果，否则拒答。
6. 有评测证据：功能评测和安全评测均数据驱动、可重复运行。
7. 评测可复现：开发集、验收集与 holdout 隔离，真值独立计算，保留 37→45→47→49 真实优化轨迹和 holdout 23/33→33/33 泛化复测结果。
8. 安全边界可证明：英文 prompt 注入由规则层确定性拦截，不依赖模型当次理解；修复后 fake 31/33→33/33，并用新 seed holdout_v3 复测。

## 8. 能力边界

- 不做未来销售预测。
- 不做因果归因。
- 不查询外部数据、竞品数据、天气、股价。
- 不做用户身份推断或隐私信息查询。
- 不执行任何写 SQL 或文件访问型 SQL。
- 当前为单用户本地分析场景，未实现多租户权限隔离；生产化需增加用户级数据源与权限边界。

## 9. 结论

当前项目已经完成从真实数据、确定性清洗、安全查询、Agent 编排、
幻觉防护、Streamlit 展示到评测报告的完整闭环。
可以作为 AI Agent / 大模型应用 / AI 数据分析岗位的求职项目进行展示。
