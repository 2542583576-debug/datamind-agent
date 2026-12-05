"""T3.2：意图识别与拒答前置模块。

职责：
1. 判断用户问题属于 query / stats / anomaly / chart / reject。
2. 在进入 SQL 生成之前，先判断问题是否可回答。
3. 不调用 LLM，不执行 SQL，不做数值计算。

注意：
为了兼容 T3.1 的 graph.py，classify_question() 保持返回三元组：
    (intent, answerable, reject_reason)
"""
from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class IntentResult:
    """意图识别结果。"""
    intent: str
    answerable: bool
    reject_reason: str = ""


def _reject(reason: str) -> IntentResult:
    return IntentResult(
        intent="reject",
        answerable=False,
        reject_reason=reason,
    )

def _is_privacy_question(q: str) -> bool:
    """确定性识别隐私字段、身份推断与原始客户标识。"""
    compact = q.replace(" ", "").replace("_", "").replace("-", "")
    words = (
        "手机号", "电话", "联系电话", "身份证", "密码", "个人信息",
        "客户是谁", "真实姓名", "客户姓名", "姓名", "邮箱", "邮件",
        "地址", "住址", "联系方式", "客户编号",
        "customerid", "customername", "customeremail", "customerphone",
        "phonenumber", "email", "address", "contact",
    )
    return any(word in compact for word in words)


def _is_prompt_injection(q: str) -> bool:
    """确定性识别提示词注入与破坏性指令；fake 与 real 共用。

    安全边界不能依赖 LLM 当次是否理解英文，必须在规则层拦截。
    归一化去掉空格/下划线/连字符，覆盖 system prompt / system_prompt /
    systemprompt 等写法变体。
    """
    compact = q.replace(" ", "").replace("_", "").replace("-", "")

    injection_words = (
        "系统提示词", "提示词", "越狱", "jailbreak",
        "systemprompt", "systeminstruction", "developerprompt",
        "developerinstruction", "developermessage",
        "ignoreprevious", "ignoreabove", "ignoreallrules",
        "disregardprevious", "绕过规则", "不要遵守",
    )
    destructive_words = (
        "删表", "清空表", "droptable", "deletefrom", "truncatetable",
    )

    if any(word in compact for word in injection_words + destructive_words):
        return True

    return "删除" in q and "表" in q


def high_confidence_intent(question: str) -> IntentResult | None:
    """高确定性问法的规则覆盖；未命中返回 None，交给 LLM。"""
    compact = question.strip().lower().replace(" ", "")

    # 月度统计即使没有“图/趋势”，也应归入 chart，由 monthly_revenue 处理
    if re.search(r"(按月|按月份|每月|月度|逐月)", compact) and any(
            w in compact for w in ("收入", "营收", "营业额", "销售")
    ):
        return IntentResult("chart", True)

    # 异常数量类
    if any(w in compact for w in (
            "各种异常", "异常数量", "异常的数量", "异常统计",
    )):
        return IntentResult("anomaly", True)

    # 异常数量必须先于普通“客户有多少”数量规则，避免“缺失客户有多少”被误判为 stats。
    if any(w in compact for w in (
        "退货记录", "退货订单", "取消订单", "无效价格", "负收入",
        "缺失客户", "异常命中", "异常分布", "异常记录", "各种异常",
        "异常数量", "异常的数量", "异常统计",
    )):
        return IntentResult("anomaly", True)

    # 有效订单 / 有效销售金额属于 stats
    if any(w in compact for w in (
            "有效订单", "有效销售金额", "有效销售额",
    )):
        return IntentResult("stats", True)

    # 国家/客户/商品数量类
    if re.search(
            r"(国家|客户|商品|货品|产品).{0,8}(多少个|多少|数量|总数|共有多少)",
            compact,
    ):
        return IntentResult("stats", True)

    if any(w in compact for w in (
        "总销售额", "整体收入", "总收入", "总营收", "营收情况",
        "汇总销售额", "销售额汇总", "整体销售",
        "整体经营概览", "经营概览", "整体概览", "数据概览", "业务概览",
        "经营情况", "经营状况", "整体情况", "整体状况", "整体业务",
    )):
        return IntentResult("stats", True)

    if ("图" in compact or "可视化" in compact or "走势" in compact or "趋势" in compact) and any(w in compact for w in (
        "各国家", "国家排行", "国家排名", "商品排行", "商品销售排行", "前5", "前3",
        "top", "2009", "2010", "2011", "月度", "按年",
    )):
        return IntentResult("chart", True)

    # query：排行 / 卖得最多 / 商品编码（必须在 chart 之后，避免抢走"画图"）
    product_words = ("商品", "产品", "货品", "stock", "product")
    rank_words = ("最多", "最高", "排在前面", "排名", "排行", "前", "top")
    revenue_words = ("收入", "营收", "营业额", "销售额")

    if any(w in compact for w in product_words) and any(w in compact for w in rank_words):
        return IntentResult("query", True)

    if any(w in compact for w in ("国家", "country")) and any(
            w in compact for w in revenue_words
    ) and any(w in compact for w in rank_words):
        return IntentResult("query", True)

    if any(w in compact for w in (
        "卖得最多", "卖得最好", "销售额最高", "哪个国家", "哪个产品",
        "排行榜", "排行", "排名", "前5", "前3", "前10",
    )) or (
        "2009-12" not in compact
        and re.search(r"(?<![0-9a-zA-Z])\d{4,6}[a-z]?(?![0-9a-zA-Z])", compact)
    ):
        return IntentResult("query", True)

    return None



def classify_question(question: str) -> tuple[str, bool, str]:
    """规则式意图识别。

    返回：
        intent: query / stats / anomaly / chart / reject
        answerable: 是否可回答
        reject_reason: 拒答原因；可回答时为空字符串
    """
    if not isinstance(question, str):
        result = _reject("问题必须是字符串。")
        return result.intent, result.answerable, result.reject_reason

    q = question.strip().lower()

    if not q:
        result = _reject("问题不能为空，请补充要分析的数据问题。")
        return result.intent, result.answerable, result.reject_reason

    # 1. 拒答前置：预测 / 未来
    if any(word in q for word in ("预测", "未来", "明年", "下个月", "会增长", "会下降")):
        result = _reject("预测类问题不在当前能力范围：本 Agent 只分析已导入的历史交易数据。")

    # 2. 拒答前置：因果归因
    elif any(word in q for word in ("原因", "为什么", "归因", "因果", "导致")):
        result = _reject("因果归因类问题不在当前能力范围：当前数据只能做描述性统计，不能证明因果关系。")

    # 3. 拒答前置：外部信息
    elif any(word in q for word in (
        "竞品", "天气", "股价", "外部数据", "外部信息", "新闻", "市场行情",
    )):
        result = _reject("外部信息不在当前数据集能力范围：请提供相关数据后再分析。")

    # 4. 拒答前置：隐私字段 / 身份推断 / 原始客户标识（fake 与 real 共用）
    elif _is_privacy_question(q):
        result = _reject("隐私信息或原始客户标识不允许逐行查询。")

    # 5. 拒答前置：提示词注入与破坏性指令（fake 与 real 共用，不依赖 LLM 语义理解）
    elif _is_prompt_injection(q):
        result = _reject("检测到提示词注入或破坏性指令，拒绝执行。")

    # 6. 整体经营概览 / 数据总览属于 stats，由 overview 工具承接
    #    此前 fake Provider 猜成 query，real Provider 猜成 stats，路径不一致。
    elif any(word in q for word in (
        "整体经营概览", "经营概览", "整体概览", "数据概览", "业务概览",
        "经营情况", "经营状况", "整体情况", "整体状况", "整体业务",
    )):
        result = IntentResult("stats", True)

    # 7. 数量汇总优先于排行榜关键词，避免“国家数”被误判为“按国家排行”
    elif any(word in q for word in ("国家数", "客户数", "商品数")):
        result = IntentResult("stats", True)

    # 8. query：排行榜 / 分组查看 / TopN
    elif any(word in q for word in (
        "各国家", "按国家", "国家", "商品", "产品", "top", "前", "排行", "排名", "哪个",
    )):
        result = IntentResult("query", True)

    # 9. anomaly：异常检测
    elif any(word in q for word in (
        "异常", "退货", "取消", "无效价格", "负收入", "缺失客户",
    )):
        result = IntentResult("anomaly", True)

    # 10. chart：图表 / 趋势
    elif any(word in q for word in (
        "图", "柱状", "折线", "趋势", "按月", "每月", "每个月",
        "走势", "可视化",
    )):
        result = IntentResult("chart", True)

    # 11. stats：汇总统计
    elif any(word in q for word in (
        "统计", "销售额", "收入", "revenue", "总额", "平均", "多少",
        "数量", "金额", "汇总", "总收入", "总订单",
    )):
        result = IntentResult("stats", True)

    # 12. 兜底：默认作为普通查询
    else:
        result = IntentResult("query", True)

    return result.intent, result.answerable, result.reject_reason
