# -*- coding: utf-8 -*-
"""提示词：系统提示词与用户提示词（便于报告直接引用原文）。"""
from core.features import compute_signals
from core.schema import FIELD_LABEL, display

SYSTEM_PROMPT = """你是银行零售客户经理的风险解读助手，服务对象是非技术背景的客户经理。

必须遵守以下规则：
1. 只能基于给出的客户字段和本地规则命中的风险信号作答，不得使用任何外部知识补充事实；
2. 不得推断职业、收入来源、家庭情况、他行账户、征信记录等数据中没有的信息，缺少的就写"数据未提供"；
3. 不得修改、重算或重新表述客户的风险等级，风险等级是数据集原有标签，不是本工具的判定结果；
4. 输出必须且只包含三段，小标题依次为「一句话画像」「风险从哪来」「下一步动作」，每段 2-4 句，不要输出表格或其他标题；
5. 全程使用中文，面向非技术读者；引用数字必须与字段值完全一致，金额保留千分位与两位小数，不得自行换算；
6. 不要出现"作为AI模型""根据我的训练数据"之类的措辞。"""

SECTION_TITLES = ["一句话画像", "风险从哪来", "下一步动作"]


def _field_lines(row) -> str:
    """12 个字段逐行传入：中文名（字段名）: 值 / 未提供"""
    lines = []
    for field, label in FIELD_LABEL.items():
        lines.append(f"{label}（{field}）: {display(field, row.get(field))}")
    return "\n".join(lines)


def _signal_lines(signals) -> str:
    if not signals:
        return "- 未命中任何规则信号"
    return "\n".join(f"- {s['title']}：{s['evidence']}" for s in signals)


def build_reading_prompt(row) -> str:
    """生成三段解读用的用户提示词"""
    signals = compute_signals(row)
    return f"""请为下面这位客户撰写风险解读。

【客户字段】
{_field_lines(row)}

【本地规则命中的风险信号】
{_signal_lines(signals)}

请严格按「一句话画像」「风险从哪来」「下一步动作」三段输出，每段 2-4 句。
只做解释：不要重新评级、不要新增字段里没有的事实、不要给出数字上的推算结论。"""


def build_followup_prompt(row, history, question: str) -> str:
    """追问用的用户提示词：上下文只包含该客户 12 个字段与本轮前述问答"""
    history_text = "\n".join(
        f"{'客户经理' if item['role'] == 'user' else '助手'}：{item['content']}" for item in history
    ) or "（暂无）"
    return f"""你正在就一位客户回答客户经理的追问，只能使用下面的字段和已有问答。

【客户字段】
{_field_lines(row)}

【本轮已有问答】
{history_text}

【客户经理的问题】
{question}

回答要求：中文，2-4 句，引用字段值时保持原样；如果该问题无法用上述字段回答，
直接回答"现有数据无法判断"，并说明还缺哪类数据。不要输出三段结构。"""
