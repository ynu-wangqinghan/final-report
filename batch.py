# -*- coding: utf-8 -*-
"""批量行动清单：给勾选的客户挑出最需关注的信号，并给出四选一的建议动作。"""
import pandas as pd

from core.features import compute_signals, top_signal
from core.schema import MISSING, display, is_missing, numeric_value

ACTIONS = ["电话核实", "补充资料", "降额观察", "常规维护"]


def decide_action(row, signals) -> tuple:
    """返回 (建议动作, 一句原因)，动作限定为四选一"""
    overdue = numeric_value(row, "overdue_count") or 0
    defaulted = numeric_value(row, "is_default") == 1
    keys = {s["key"] for s in signals}

    if defaulted or overdue >= 2:
        return "电话核实", f"is_default={display('is_default', row.get('is_default'))}、" \
                           f"overdue_count={display('overdue_count', row.get('overdue_count'))}，" \
                           "需电话确认真实还款能力"
    if is_missing(row.get("age")) or is_missing(row.get("city")):
        missing = "、".join(k for k in ("age", "city") if is_missing(row.get(k)))
        return "补充资料", f"{missing} 缺失，信息不全影响判断"
    if "thin_buffer" in keys:
        return "降额观察", "账户余额不足月均消费的 6 倍，现金缓冲偏薄"
    if "idle_balance" in keys:
        return "降额观察", "余额远超月消费，资金沉淀异常，需观察是否为过桥资金"
    if "loan_with_overdue" in keys:
        return "电话核实", f"overdue_count={display('overdue_count', row.get('overdue_count'))}，" \
                           "有贷款且出现逾期，需确认原因"
    return "常规维护", f"未命中高风险信号（余额 {display('balance', row.get('balance'))} 元）"


def _short(text: str, limit: int = 34) -> str:
    """信号证据太长时截断，保证清单在一屏内可读"""
    return text if len(text) <= limit else text[:limit] + "…"


def build_checklist(df: pd.DataFrame) -> pd.DataFrame:
    """按客户逐行生成清单"""
    rows = []
    for _, row in df.iterrows():
        signals = compute_signals(row)
        top = top_signal(signals)
        action, reason = decide_action(row, signals)
        rows.append({
            "客户ID": row["customer_id"],
            "风险等级": row["risk_level"],
            "最需关注信号": f"{top['title']}（{_short(top['evidence'])}）",
            "建议动作": action,
            "动作原因": reason,
        })
    return pd.DataFrame(rows, columns=["客户ID", "风险等级", "最需关注信号", "建议动作", "动作原因"])


def to_markdown(checklist: pd.DataFrame, stamp: str) -> str:
    """导出清单为 Markdown"""
    lines = [f"# 客户跟进清单（{stamp}）", "",
             f"共 {len(checklist)} 位客户；风险等级为数据集原有标签，非本工具判定结果。", ""]
    lines.append("| " + " | ".join(checklist.columns) + " |")
    lines.append("| " + " | ".join(["---"] * len(checklist.columns)) + " |")
    for _, row in checklist.iterrows():
        lines.append("| " + " | ".join(str(row[c]) for c in checklist.columns) + " |")
    return "\n".join(lines) + "\n"


def to_csv_bytes(checklist: pd.DataFrame) -> bytes:
    """导出清单为 CSV（带 BOM，Excel 打开不乱码）"""
    return checklist.to_csv(index=False).encode("utf-8-sig")


__all__ = ["ACTIONS", "build_checklist", "decide_action", "to_markdown", "to_csv_bytes", "MISSING"]
