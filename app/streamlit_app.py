"""T3.6：DataMind Agent Streamlit 薄演示壳。

启动：
    .venv/Scripts/python.exe -m streamlit run app/streamlit_app.py

职责：
1. 输入问题
2. 调用 graph.run()
3. 展示回答、trace、SQL、查询结果、图表 spec

边界：
1. 不计算数字
2. 不拼接 SQL
3. 不绕过高风险拦截
4. 不展示 API Key
"""
from __future__ import annotations

from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import pandas as pd
import streamlit as st

from app.state_view import (
    answer_text,
    build_chart_spec_from_state,
    result_table,
    safe_config_view,
    sql_view,
    summary_metrics,
    trace_nodes,
)
from src.config import Config
from src.exceptions import DataValidationError
from src.graph import run


cfg = Config.from_env()
config_view = safe_config_view(cfg)

st.set_page_config(
    page_title="DataMind Agent",
    page_icon="📊",
    layout="wide",
)

st.title("DataMind Agent")
st.caption("自然语言交易数据分析 · LLM 只做理解与解释，计算由程序完成")

with st.sidebar:
    st.subheader("运行状态")
    st.write(f"LLM 模式：{config_view['llm_mode']}")
    st.write(f"模型：{config_view['qwen_model']}")
    st.write(f"数据库：{config_view['db_path']}")
    st.write(f"最大返回行数：{config_view['max_query_rows']}")
    st.info("API Key 从环境变量读取，不会在界面展示。")

question = st.text_input(
    "请输入你的问题",
    value="查询各国家销售额前5",
)

run_clicked = st.button("运行分析")

if run_clicked:
    with st.spinner("正在分析..."):
        state = run(question)
    st.session_state["last_state"] = state

state = st.session_state.get("last_state")

if state is None:
    st.info("点击“运行分析”开始。")
    st.stop()

metrics = summary_metrics(state)

col1, col2, col3, col4 = st.columns(4)
col1.metric("意图", metrics["intent"])
col2.metric("返回行数", metrics["row_count"])
col3.metric("数字校验", "通过" if metrics["answer_ok"] else "未通过")
col4.metric("可回答", "是" if metrics["answerable"] else "否")

st.subheader("回答")
st.write(answer_text(state))

if metrics["reject_reason"]:
    st.warning(metrics["reject_reason"])

tab_trace, tab_sql, tab_result, tab_chart = st.tabs(
    ["执行轨迹", "SQL 与校验", "查询结果", "图表"]
)

with tab_trace:
    st.write("节点路径：")
    st.code(" → ".join(trace_nodes(state)))

    st.write("完整 trace：")
    st.json(state.get("trace", []))

with tab_sql:
    info = sql_view(state)

    st.write("原始 SQL 草稿：")
    st.code(info["sql"] or "（未生成）", language="sql")

    st.write("校验后 SQL：")
    st.code(info["safe_sql"] or "（未生成）", language="sql")

    st.write("校验结果：")
    st.json(info["validation"])

    if info["retry_count"]:
        st.write(f"重试次数：{info['retry_count']}")
        st.json(info["retry_history"])

with tab_result:
    result = result_table(state)

    if result["rows"]:
        df = pd.DataFrame(result["rows"], columns=result["columns"])
        st.dataframe(df, use_container_width=True)
    else:
        st.info("当前状态没有可展示的查询结果。")

with tab_chart:
    result = result_table(state)

    if not result["rows"]:
        st.info("当前状态没有可绘制的确定性结果。")
    else:
        columns = result["columns"]

        default_y = "revenue" if "revenue" in columns else (
            columns[1] if len(columns) > 1 else columns[0]
        )

        x_col = st.selectbox(
            "X 字段",
            options=columns,
            index=0,
        )

        y_col = st.selectbox(
            "Y 字段",
            options=columns,
            index=columns.index(default_y),
        )

        chart_type = st.radio(
            "图表类型",
            options=["bar", "line"],
            horizontal=True,
        )

        try:
            spec = build_chart_spec_from_state(
                state,
                x=x_col,
                y=y_col,
                chart_type=chart_type,
            )

            if spec is None:
                st.info("无法从当前状态生成图表 spec。")
            else:
                st.caption(spec["title"])

                spec_columns = spec["data"]["columns"]
                spec_rows = spec["data"]["rows"]

                chart_df = pd.DataFrame(
                    spec_rows,
                    columns=spec_columns,
                ).set_index(x_col)

                if chart_type == "bar":
                    st.bar_chart(chart_df[y_col])
                else:
                    st.line_chart(chart_df[y_col])

                with st.expander("查看图表 spec"):
                    st.json(spec)

        except DataValidationError as exc:
            st.warning(f"无法生成图表：{exc}")
