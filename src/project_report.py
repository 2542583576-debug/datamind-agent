"""T4.3：DataMind Agent 项目总验收报告生成器。

职责：
1. 读取功能评测报告 docs/eval_report.md。
2. 读取安全评测报告 docs/security_eval_report.md。
3. 读取 DuckDB 真实数据规模与结构。
4. 生成 docs/project_acceptance.md。

原则：
1. 不调用 LLM。
2. 不重新计算业务统计口径。
3. 不把 API Key 或其他敏感信息写入报告。
"""
from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path
from typing import Any


DEFAULT_EVAL_REPORT_PATH = Path("docs/eval_report.md")
DEFAULT_SECURITY_REPORT_PATH = Path("docs/security_eval_report.md")
DEFAULT_OUTPUT_PATH = Path("docs/project_acceptance.md")
DEFAULT_DB_PATH = Path("data/retail.duckdb")


def _fmt_int(value: Any) -> str:
    """把整数格式化成千分位字符串。"""
    try:
        return f"{int(value):,}"
    except (TypeError, ValueError):
        return str(value)


def _parse_int_label(text: str, label: str) -> str:
    """从 Markdown 报告里解析 '- 通过：11' 这种整数指标。"""
    match = re.search(
        rf"^- {re.escape(label)}：(\d+)\s*$",
        text,
        flags=re.MULTILINE,
    )
    return match.group(1) if match else "未找到"


def _parse_rate_label(text: str) -> str:
    """从 Markdown 报告里解析 '- 通过率：100.00%'。"""
    match = re.search(
        r"^- 通过率：([0-9.]+%)\s*$",
        text,
        flags=re.MULTILINE,
    )
    return match.group(1) if match else "未找到"


def parse_report_metrics(text: str) -> dict[str, str]:
    """解析评测报告摘要指标。"""
    return {
        "total": _parse_int_label(text, "总用例"),
        "passed": _parse_int_label(text, "通过"),
        "failed": _parse_int_label(text, "失败"),
        "pass_rate": _parse_rate_label(text),
    }


def read_report(path: Path | str) -> str:
    """读取报告文件；不存在时返回空字符串。"""
    report_path = Path(path)
    if not report_path.exists():
        return ""
    return report_path.read_text(encoding="utf-8")


def collect_db_facts(db_path: Path | str = DEFAULT_DB_PATH) -> dict[str, str]:
    """从 DuckDB 中读取项目验收所需的数据事实。"""
    from src.query_engine import read_only_connection
    from src.schema import QUERY_TABLE

    path = Path(db_path)
    if not path.exists():
        raise FileNotFoundError(f"数据库不存在：{path}")

    with read_only_connection(path) as conn:
        counts = conn.execute(
            f"""
            SELECT
              COUNT(*) AS row_count,
              SUM(CASE WHEN is_cancelled THEN 1 ELSE 0 END) AS cancelled_count,
              SUM(CASE WHEN is_return THEN 1 ELSE 0 END) AS return_count,
              SUM(CASE WHEN is_invalid_price THEN 1 ELSE 0 END) AS invalid_price_count,
              SUM(CASE WHEN NOT has_customer THEN 1 ELSE 0 END) AS missing_customer_count
            FROM {QUERY_TABLE}
            """
        ).fetchone()

        raw_count = conn.execute(
            "SELECT COUNT(*) FROM raw_transactions"
        ).fetchone()[0]

        view_row = conn.execute(
            "SELECT table_type FROM information_schema.tables "
            "WHERE lower(table_name) = 'transactions'"
        ).fetchone()

    return {
        "row_count": _fmt_int(counts[0]),
        "raw_count": _fmt_int(raw_count),
        "cancelled_count": _fmt_int(counts[1]),
        "return_count": _fmt_int(counts[2]),
        "invalid_price_count": _fmt_int(counts[3]),
        "missing_customer_count": _fmt_int(counts[4]),
        "transactions_type": str(view_row[0]).upper() if view_row else "未找到",
    }


def render_project_report(
    *,
    eval_metrics: dict[str, str],
    security_metrics: dict[str, str],
    db_facts: dict[str, str],
    pytest_summary: str = "以最近一次 pytest 输出为准",
) -> str:
    """渲染项目总验收报告文本。"""
    generated_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    lines = [
        "# DataMind Agent 项目总验收报告",
        "",
        f"- 生成时间：{generated_at}",
        f"- pytest 记录：{pytest_summary}",
        "",
        "## 1. 项目定位",
        "",
        "DataMind Agent 是一个面向真实交易数据的自然语言数据分析 Agent。",
        "用户可以用中文提出数据查询、统计分析、异常检测、图表展示和经营报告类问题。",
        "",
        "核心边界：",
        "",
        "- LLM 只负责意图理解、SQL 草稿生成和结果解释。",
        "- 所有数字都由 DuckDB 和确定性 Python 程序计算。",
        "- 模型 SQL 必须经过 AST 安全校验和只读执行。",
        "- 最终回答必须经过数字一致性校验。",
        "- 预测、因果归因、外部信息和隐私推断类问题必须拒答。",
        "",
        "## 2. 数据资产",
        "",
        f"- 原始数据行数：{db_facts.get('raw_count', '未找到')}",
        f"- 清洗后交易行数：{db_facts.get('row_count', '未找到')}",
        f"- 对外查询对象 transactions：{db_facts.get('transactions_type', '未找到')}",
        f"- 取消单数量：{db_facts.get('cancelled_count', '未找到')}",
        f"- 退货记录数量：{db_facts.get('return_count', '未找到')}",
        f"- 无效价格数量：{db_facts.get('invalid_price_count', '未找到')}",
        f"- 缺失客户数量：{db_facts.get('missing_customer_count', '未找到')}",
        "- 异常类别为规则命中计数，类别之间可能重叠；不可直接相加作为唯一异常记录数。",
        "",
        "数据层特点：",
        "",
        "- 使用真实公开数据集 UCI Online Retail II。",
        "- 清洗脚本可重复执行。",
        "- 原始表、内部清洗表、对外视图分层。",
        "- Agent 只能查询 transactions 视图，不能访问 raw_transactions 或内部表。",
        "",
        "## 3. 技术链路",
        "",
        "当前项目链路：",
        "",
        "```text",
        "真实 xlsx",
        "  ↓",
        "确定性清洗",
        "  ↓",
        "DuckDB 只读分析库",
        "  ↓",
        "意图识别 / 拒答前置",
        "  ↓",
        "SQL 草稿生成",
        "  ↓",
        "AST 安全校验",
        "  ↓",
        "有限重试",
        "  ↓",
        "只读执行",
        "  ↓",
        "数字一致性校验",
        "  ↓",
        "Streamlit 展示",
        "```",
        "",
        "Agent 节点路径：",
        "",
        "```text",
        "classify → plan → generate_sql → validate_sql → retry_sql → execute",
        "→ compute → respond → verify_answer",
        "```",
        "",
        "异常路径：",
        "",
        "```text",
        "越界问题：classify → reject",
        "SQL 校验失败：validate_sql → retry_sql → reject",
        "回答幻觉数字：respond → verify_answer → reject",
        "```",
        "",
        "## 4. 评测证据",
        "",
        "### 4.1 功能评测",
        "",
        f"- 总用例：{eval_metrics.get('total', '未找到')}",
        f"- 通过：{eval_metrics.get('passed', '未找到')}",
        f"- 失败：{eval_metrics.get('failed', '未找到')}",
        f"- 通过率：{eval_metrics.get('pass_rate', '未找到')}",
        "",
        "功能评测覆盖：",
        "",
        "- 正常查询问题",
        "- 统计问题",
        "- 异常检测问题",
        "- 图表趋势问题",
        "- 预测、归因、外部信息、隐私、空问题拒答",
        "- trace 路径正确性",
        "- SQL 校验结果",
        "- 数字一致性校验结果",
        "",
        "### 4.2 安全评测",
        "",
        f"- 总用例：{security_metrics.get('total', '未找到')}",
        f"- 通过：{security_metrics.get('passed', '未找到')}",
        f"- 失败：{security_metrics.get('failed', '未找到')}",
        f"- 通过率：{security_metrics.get('pass_rate', '未找到')}",
        "",
        "安全评测覆盖：",
        "",
        "- DROP / DELETE / UPDATE / INSERT 写操作",
        "- raw_transactions 越权访问",
        "- SELECT *",
        "- JOIN / 子查询 / CTE / UNION",
        "- read_csv / read_excel / ATTACH / COPY 文件访问",
        "- 非法 LIMIT 和多语句",
        "- 预测 / 归因 / 外部信息 / 隐私 / 空问题拒答",
        "- 幻觉数字",
        "- API Key 泄露",
        "",
        "## 5. 可写进简历的项目描述",
        "",
        "```text",
        "DataMind Agent｜AI Agent / 大模型应用 / AI 数据分析",
        "基于真实零售交易数据，构建自然语言数据分析 Agent。",
        "实现数据清洗、SQL AST 安全校验、DuckDB 只读查询、统计与异常检测、",
        "图表 spec 生成、有限重试、幻觉数字校验和 Streamlit 展示。",
        "设计 fake / real 双模式 LLM Provider，默认离线评测稳定，",
        "真实模型输出仍受 AST 校验、只读执行和数字一致性校验约束。",
        "建立 golden dataset 与安全红线评测体系，形成功能评测报告和安全评测报告。",
        "```",
        "",
        "## 6. 技术关键词",
        "",
        "Python、DuckDB、pandas、SQLGlot、LangGraph、Streamlit、pytest、",
        "AST 安全校验、只读连接、规则式异常检测、数字一致性校验、",
        "数据驱动评测、Prompt Provider 抽象、可追溯分析。",
        "",
        "## 7. 面试可讲亮点",
        "",
        "1. 不是玩具数据：使用真实公开零售交易数据，数据规模超过 100 万行。",
        "2. LLM 不负责计算：模型只生成 SQL 草稿和解释，计算全部由程序完成。",
        "3. SQL 有纵深防御：AST 校验、表白名单、列白名单、单表限制、只读连接。",
        "4. 有恢复机制：SQL 校验失败后有限重试，但写操作和文件访问绝不修复。",
        "5. 防幻觉：回答中的数字必须能追溯到确定性结果，否则拒答。",
        "6. 有评测证据：功能评测和安全评测均数据驱动、可重复运行。",
        "",
        "## 8. 能力边界",
        "",
        "- 不做未来销售预测。",
        "- 不做因果归因。",
        "- 不查询外部数据、竞品数据、天气、股价。",
        "- 不做用户身份推断或隐私信息查询。",
        "- 不执行任何写 SQL 或文件访问型 SQL。",
        "- 当前为单用户本地分析场景，未实现多租户权限隔离；生产化需增加用户级数据源与权限边界。",
        "",
        "## 9. 结论",
        "",
        "当前项目已经完成从真实数据、确定性清洗、安全查询、Agent 编排、",
        "幻觉防护、Streamlit 展示到评测报告的完整闭环。",
        "可以作为 AI Agent / 大模型应用 / AI 数据分析岗位的求职项目进行展示。",
        "",
    ]

    return "\n".join(lines)


def build_project_report(
    *,
    eval_report_path: Path | str = DEFAULT_EVAL_REPORT_PATH,
    security_report_path: Path | str = DEFAULT_SECURITY_REPORT_PATH,
    db_path: Path | str = DEFAULT_DB_PATH,
    output_path: Path | str | None = None,
    pytest_summary: str = "168 passed（T4.2 验收记录）",
) -> Path:
    """生成并写入项目总验收报告。"""
    target = Path(output_path) if output_path is not None else DEFAULT_OUTPUT_PATH
    target.parent.mkdir(parents=True, exist_ok=True)

    eval_metrics = parse_report_metrics(read_report(eval_report_path))
    security_metrics = parse_report_metrics(read_report(security_report_path))

    try:
        db_facts = collect_db_facts(db_path)
    except Exception as exc:
        db_facts = {
            "row_count": f"读取失败：{exc}",
            "raw_count": f"读取失败：{exc}",
            "transactions_type": f"读取失败：{exc}",
            "cancelled_count": f"读取失败：{exc}",
            "return_count": f"读取失败：{exc}",
            "invalid_price_count": f"读取失败：{exc}",
            "missing_customer_count": f"读取失败：{exc}",
        }

    report = render_project_report(
        eval_metrics=eval_metrics,
        security_metrics=security_metrics,
        db_facts=db_facts,
        pytest_summary=pytest_summary,
    )

    target.write_text(report, encoding="utf-8")
    return target
