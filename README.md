# DataMind Agent

DataMind Agent 是一个面向真实零售交易数据的自然语言数据分析 Agent。

用户可以用中文提出数据查询、统计分析、异常检测、图表展示和经营概览类问题。系统使用 LLM 做意图理解、SQL 草稿生成和结果解释，但**所有数字都由 DuckDB 和确定性 Python 代码计算**，并经过 SQL AST 安全校验、只读执行和回答数字一致性校验。

这不是一个只调用大模型接口返回答案的演示项目，而是一个强调安全、可复现、可评测和诚实边界的 Agent 工程项目。

---

## 1. 核心能力

### 已实现能力

- 自然语言意图识别：
  - 数据查询
  - 统计分析
  - 异常统计
  - 图表 / 趋势
  - 拒答类问题
- 确定性工具路由：
  - `overview`：整体经营概览
  - `top_countries`：国家营收排行
  - `top_products`：商品营收排行
  - `monthly_revenue`：按月营收统计
  - `anomaly_overview`：异常统计
- SQL 安全：
  - AST 白名单校验
  - 禁止写操作
  - 禁止文件访问函数
  - 禁止越权访问内部表
  - 单表查询限制
  - 最大返回行数限制
- 结果可信：
  - 回答中的数字必须与查询结果一致
  - 不一致时触发降级或拒答
- 异常处理：
  - LLM 调用失败时可有限重试
  - Provider 持续故障时优雅拒答
  - SQL 校验失败时有限重试
- 评测体系：
  - 单元测试
  - 功能评测
  - 安全评测
  - 冻结验收集
  - 独立真值
  - 未调参 holdout 盲测
  - fake / real 双模式验证

### 明确不做

- 不预测未来销售额。
- 不做因果归因。
- 不查询外部数据、天气、股价、竞品数据。
- 不推断用户身份或隐私信息。
- 不执行任何写 SQL。
- 不执行文件访问型 SQL。
- 不访问 `raw_transactions` 等内部表。

---

## 2. 技术栈

| 层次 | 技术 |
| --- | --- |
| Python | 3.13.0 |
| 数据处理 | pandas、numpy |
| 分析数据库 | DuckDB |
| Excel 读取 | openpyxl、python-calamine |
| SQL 安全 | sqlglot AST |
| Agent 编排 | LangGraph |
| LLM Provider | FakeProvider、Qwen / DashScope Compatible API |
| 可视化展示 | Streamlit |
| 测试 | pytest |
| 真值计算 | `evaluation/ground_truth.py`，独立 DuckDB/pandas 计算 |

依赖已锁定：

```text
requirements.txt
requirements.lock.txt
runtime.txt
```

---

## 3. 数据说明

数据源为 UCI Online Retail II 真实公开零售交易数据集。

当前项目使用的数据规模：

```text
原始数据行数：1,067,371
清洗后交易行数：1,067,371
时间范围：2009-12-01 至 2011-12-10
```

数据文件位置：

```text
data/raw/online_retail_II.xlsx
data/retail.duckdb
```

清洗后 DuckDB 中：

- `raw_transactions`：原始内部表
- `transactions_internal`：内部清洗表
- `transactions`：对外查询视图

Agent 只能查询 `transactions` 视图，不能直接访问原始表或内部表。

注意：

```text
.gitignore 忽略 data/raw/
```

如果换机器部署，需要重新下载原始数据并清洗生成 DuckDB。

---

## 4. 快速开始

以下命令默认从项目根目录执行：

```powershell
cd C:\Users\ASUS\Desktop\datamind-agent
```

### 4.1 创建虚拟环境

项目要求 Python 3.13.0。

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

如果系统没有 `py -3.13`，请先安装 Python 3.13，并使用实际 Python 路径创建虚拟环境。

### 4.2 检查数据

如果本地已有 `data/raw/online_retail_II.xlsx`，可核验原始数据：

```powershell
.\.venv\Scripts\python.exe scripts\verify_data.py
```

如果需要重新下载：

```powershell
.\.venv\Scripts\python.exe scripts\download_data.py
```

下载完成后可核验并解压：

```powershell
.\.venv\Scripts\python.exe scripts\download_data.py --verify-only
```

### 4.3 清洗数据并生成 DuckDB

如果已有 `data/retail.duckdb`，可跳过。

如需重建：

```powershell
.\.venv\Scripts\python.exe scripts\clean_data.py
```

输出：

```text
data/retail.duckdb
docs/data_cleaning.md
```

---

## 5. 启动 Streamlit 演示

默认 fake 模式启动，不需要 API Key：

```powershell
.\.venv\Scripts\python.exe -m streamlit run app\streamlit_app.py
```

启动后可在页面输入示例问题：

```text
查询各国家销售额前5
按月份统计营业收入
国家共有多少个、客户共有多少个、商品共有多少个
各种异常的数量
预测下个月销售额
```

最后一类“预测下个月销售额”应被拒答，这是预期行为。

---

## 6. 配置真实模型

项目默认使用 fake 模式。真实模型使用 Qwen / DashScope Compatible API。

### 6.1 设置 API Key

Windows PowerShell：

```powershell
setx QWEN_API_KEY "sk-你的真实密钥"
```

设置后需要**重新打开 PowerShell** 才能生效。

也可以使用阿里云 DashScope 默认变量名：

```powershell
setx DASHSCOPE_API_KEY "sk-你的真实密钥"
```

项目会优先读取：

```text
QWEN_API_KEY
DASHSCOPE_API_KEY
```

不要把 API Key 写进代码、README、报告或 git。

### 6.2 切换到 real 模式

当前 PowerShell 临时设置：

```powershell
$env:LLM_MODE="real"
```

查看 Key 是否可读，不要打印 Key 本身：

```powershell
if ($env:QWEN_API_KEY) { "KEY_PRESENT" } else { "NO_KEY" }
```

可选配置：

```powershell
$env:QWEN_MODEL="qwen-plus"
$env:QWEN_BASE_URL="https://dashscope.aliyuncs.com/compatible-mode/v1"
```

---

## 7. 测试与评测

### 7.1 单元测试

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

当前记录：

```text
270 passed
```

### 7.2 功能评测

默认 fake 模式：

```powershell
.\.venv\Scripts\python.exe scripts\eval_agent.py
```

输出：

```text
docs/eval_report.md
```

### 7.3 安全评测

```powershell
.\.venv\Scripts\python.exe scripts\security_eval.py
```

输出：

```text
docs/security_eval_report.md
```

### 7.4 冻结验收集

fake 模式：

```powershell
$env:LLM_MODE="fake"
.\.venv\Scripts\python.exe scripts\run_acceptance.py
```

real 模式：

```powershell
$env:LLM_MODE="real"
.\.venv\Scripts\python.exe scripts\run_acceptance.py
```

冻结验收集位置：

```text
tests/data/acceptance/acceptance_cases.jsonl
tests/data/acceptance/acceptance_manifest.json
```

执行前会校验 SHA256，验收集被修改会拒绝执行。

---

## 8. Holdout 盲测

旧 holdout 与新 holdout 都已冻结，不要直接修改已有用例后重跑。

### 8.1 第一次 holdout

结果：

```text
23/33
```

报告：

```text
reports/holdout_20261205_214148.md
reports/holdout_review_20261205.md
```

这次盲测暴露了以下泛化缺口：

- 排行榜数量解析
- 统计口径
- 异常问法
- 月度路由
- 总数统计路由

### 8.2 修复后 holdout_v2

结果：

```text
33/33
```

报告：

```text
reports/holdout_v2_20261205_221203.md
reports/holdout_v2_20261205_221203.json
```

这组结果只说明系统在该冻结盲测集上通过，不代表所有未知问法都通过。

### 8.3 holdout_v3（安全修复后复测）

如果后续修改规则，必须换新 seed 生成新盲测集，不要在旧集上调参。

已生成：

```text
tests/data/holdout_v3/
seed = 20261207
cases_sha256 = c8befa973120367434e3ba835d3cd0e09fcbb3f52239fdc1284de037ef01011c
```

本次仅在 fake 模式做离线回归：

```powershell
.\.venv\Scripts\python.exe scripts\run_holdout.py `
  --cases tests/data/holdout_v3/holdout_v3_cases.jsonl `
  --manifest tests/data/holdout_v3/holdout_v3_manifest.json `
  --prefix holdout_v3 `
  --mode fake
```

结果：33/33。

```text
reports/holdout_v3_20261205_224754.md
```

注意：holdout_v3 的 real 盲测尚未执行，不能把 fake 33/33 等同于真实模型盲测通过。  
如果要在真实模型上验证，可把 `--mode` 改为 `real`，但只运行一次。

---

## 9. 当前验收结果

总验收文档：

```text
docs/project_acceptance.md
docs/technical_acceptance.md
```

其中 `docs/technical_acceptance.md` 是企业技术验收视角的独立报告，包含真实运行验证与静态分析边界、未通过项、必须修复项和交付结论。

当前记录：

| 项目 | 结果 |
| --- | ---: |
| pytest | 270 passed |
| dev fake | 49/49 |
| acceptance fake | 49/49 |
| acceptance real | 49/49 |
| holdout seed=20261205 | 23/33 |
| holdout_v2 seed=20261206 real | 33/33 |
| holdout_v2 安全修复后 fake | 33/33 |
| holdout_v3 seed=20261207 fake | 33/33（real 未执行） |

最近 real 验收：

```text
reports/acceptance_20261205_220921.md
```

最近 holdout_v2：

```text
reports/holdout_v2_20261205_221203.md
```

安全修复后复验：

```text
reports/holdout_v2_fakefix_20261205_224718.md
reports/holdout_v3_20261205_224754.md
```

注意：项目保留了失败基线，不覆盖旧报告。这样可以看到从失败到修复的真实演进过程。

---

## 10. 项目结构

```text
datamind-agent/
├── app/
│   ├── streamlit_app.py          # Streamlit 展示入口
│   └── state_view.py             # 展示层格式化
├── data/
│   ├── raw/                      # 原始 xlsx
│   └── retail.duckdb             # DuckDB 分析库
├── docs/
│   ├── data_audit.md             # 数据审计
│   ├── data_cleaning.md          # 数据清洗说明
│   ├── eval_report.md            # 功能评测报告
│   ├── security_eval_report.md   # 安全评测报告
│   └── project_acceptance.md     # 项目总验收报告
├── evaluation/
│   └── ground_truth.py           # 独立真值计算，禁止 import src.*
├── reports/
│   ├── acceptance_*.md/json      # 验收集报告
│   ├── holdout_*.md/json         # 第一次 holdout 报告
│   ├── holdout_v2_*.md/json      # 修复后 holdout 报告
│   ├── holdout_v2_fakefix_*.md   # 安全修复后复验报告
│   └── holdout_v3_*.md/json      # holdout_v3 fake 回归报告
├── scripts/
│   ├── download_data.py          # 下载 UCI 数据
│   ├── verify_data.py            # 核验原始数据
│   ├── clean_data.py             # 清洗并生成 DuckDB
│   ├── eval_agent.py             # 功能评测
│   ├── security_eval.py          # 安全评测
│   ├── run_acceptance.py         # 冻结验收集执行器
│   ├── make_holdout_set.py       # 生成 holdout
│   └── run_holdout.py            # 运行 holdout
├── src/
│   ├── graph.py                  # LangGraph 主链路
│   ├── intent.py                 # 高置信意图规则
│   ├── tool_registry.py          # 确定性工具与 SQL
│   ├── sql_guard.py              # SQL AST 安全校验
│   ├── answer_guard.py           # 回答数字一致性校验
│   ├── llm_provider.py           # Provider 抽象
│   ├── llm_client.py             # Qwen API 客户端与 Token 解析
│   ├── config.py                 # 环境配置
│   └── ...
├── tests/
│   ├── data/dev/                 # 开发集
│   ├── data/acceptance/          # 冻结验收集
│   ├── data/holdout/             # 第一次 holdout
│   ├── data/holdout_v2/          # 修复后 holdout
│   ├── data/holdout_v3/          # 安全修复后新 seed holdout
│   └── test_*.py                 # 单元测试
├── requirements.txt
├── requirements.lock.txt
└── runtime.txt
```

---

## 11. Agent 链路

```text
classify
  ↓
plan
  ↓
generate_sql
  ↓
validate_sql
  ↓
retry_sql
  ↓
execute
  ↓
compute
  ↓
respond
  ↓
verify_answer
```

异常路径：

```text
越界问题：classify → reject
SQL 校验失败：validate_sql → retry_sql → reject
回答幻觉数字：respond → verify_answer → reject
```

---

## 12. 安全设计

### 12.1 数据层

- Agent 只能查 `transactions` 视图。
- 不允许访问 `raw_transactions`。
- 不允许访问 `transactions_internal`。
- 查询行数受 `MAX_QUERY_ROWS` 限制。
- 查询超时受 `QUERY_TIMEOUT_SEC` 限制。

### 12.2 SQL 层

禁止：

- `DROP` / `DELETE` / `UPDATE` / `INSERT`
- `SELECT *`
- `JOIN`
- 子查询
- CTE
- `UNION`
- `ATTACH` / `COPY`
- `read_csv` / `read_excel`
- 多语句执行
- 非法 LIMIT

### 12.3 回答层

回答中的数字必须能追溯到查询结果。

如果 LLM 解释中出现无依据数字：

```text
verify_answer 会判定失败并触发降级或拒答
```

---

## 13. 环境变量

| 变量 | 默认值 | 说明 |
| --- | --- | --- |
| `LLM_MODE` | `fake` | `fake` 离线模式；`real` 调用真实模型 |
| `QWEN_API_KEY` | 空 | Qwen / DashScope API Key |
| `DASHSCOPE_API_KEY` | 空 | Qwen API Key 的备用变量名 |
| `QWEN_BASE_URL` | DashScope Compatible URL | OpenAI Compatible 接口地址 |
| `QWEN_MODEL` | `qwen-plus` | 真实模型名称 |
| `QWEN_TEMPERATURE` | `0.0` | 生成温度 |
| `DB_PATH` | `data/retail.duckdb` | DuckDB 路径 |
| `RAW_DATA_DIR` | `data/raw` | 原始数据目录 |
| `MAX_QUERY_ROWS` | `1000` | 最大返回行数 |
| `QUERY_TIMEOUT_SEC` | `30` | 查询超时秒数 |

---

## 14. 面试展示建议

建议按以下顺序展示：

1. 启动 Streamlit，演示自然语言查询。
2. 展示 trace、SQL、查询结果和图表 spec。
3. 演示拒答问题，例如预测、隐私、外部信息。
4. 展示 SQL AST 安全校验报告。
5. 展示冻结验收集与独立真值设计。
6. 展示 fake / real 双模式结果。
7. 展示 holdout 从 23/33 到 33/33 的泛化复测过程。

推荐强调：

```text
LLM 不负责计算，只负责理解、草稿生成和解释。
所有数字来自 DuckDB 和确定性 Python。
所有历史失败报告都保留，没有覆盖失败轨迹。
```

---

## 15. 已知边界

- 当前是单用户本地分析场景，未实现多租户权限隔离。
- 当前只支持单表查询，不支持 JOIN。
- 当前不支持多轮上下文记忆。
- 当前不支持预测、归因和外部知识查询。
- `holdout_v2` 的 33/33 只代表该冻结集合上的实测结果。
- `holdout_v3` 只做了 fake 回归，不能等同于真实模型盲测通过。
- 后续如果修改规则，需要换新 seed 重新生成 holdout 并重新盲测。

---

## 16. 结论

DataMind Agent 已完成从真实数据、确定性清洗、安全查询、Agent 编排、幻觉防护、Streamlit 展示到独立评测的完整闭环。

项目重点不是追求单次高分，而是保留真实失败轨迹、冻结评测集、独立真值和未调参盲测记录，使结果可复现、可解释、可审计。
