# -*- coding: utf-8 -*-
"""本地规则：从 12 个字段里算出「系统自动标注的风险信号」。

要求：
- 纯函数，不依赖 Streamlit，可单独运行（见文件末尾 __main__ 演示）；
- 每条信号必须附触发证据，证据里只能出现原始字段值和由字段直接算出的倍数；
- 只做提示，不改写 risk_level，也不输出任何新的评级数字。
"""
import os
import sys

import pandas as pd

# 允许直接 python core/features.py 单独运行：把项目根目录加入模块搜索路径
if __package__ in (None, ""):
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.schema import display, is_missing, numeric_value  # noqa: E402

# 信号优先级（数字越小越需要在批量清单里优先关注）
PRIORITY = {
    "history_default": 1,
    "multi_overdue": 2,
    "loan_with_overdue": 3,
    "thin_buffer": 4,
    "idle_balance": 5,
    "new_high_density": 6,
    "incomplete_info": 7,
}


def _signal(key: str, title: str, evidence: str) -> dict:
    return {"key": key, "title": title, "evidence": evidence, "priority": PRIORITY[key]}


def compute_signals(row: pd.Series) -> list:
    """返回命中的风险信号列表，按优先级升序排列"""
    signals = []

    # 1. 历史违约
    if numeric_value(row, "is_default") == 1:
        signals.append(_signal("history_default", "历史违约记录",
                               f"is_default={display('is_default', row.get('is_default'))}"))

    # 2. 有贷且有逾期
    overdue = numeric_value(row, "overdue_count")
    loan = numeric_value(row, "loan_flag")
    if overdue is not None and loan is not None and overdue >= 1 and loan == 1:
        signals.append(_signal("loan_with_overdue", "有贷且有逾期",
                               f"overdue_count={display('overdue_count', overdue)}，"
                               f"loan_flag={display('loan_flag', loan)}"))

    # 3. 多次逾期
    if overdue is not None and overdue >= 2:
        signals.append(_signal("multi_overdue", "多次逾期",
                               f"overdue_count={display('overdue_count', overdue)}"))

    # 4. 新账户高产品密度（关系浅、产品多）
    months = numeric_value(row, "account_age_months")
    products = numeric_value(row, "product_count")
    if months is not None and products is not None and months < 24 and products >= 5:
        signals.append(_signal("new_high_density", "新账户高产品密度",
                               f"account_age_months={int(months)}，product_count={int(products)}"
                               f"（开户<24 个月且产品数≥5）"))

    # 5. 现金缓冲不足半年
    balance = numeric_value(row, "balance")
    spend = numeric_value(row, "avg_monthly_spend")
    if balance is not None and spend is not None and spend > 0 and balance < spend * 6:
        signals.append(_signal("thin_buffer", "现金缓冲不足半年",
                               f"balance={display('balance', balance)} 元 < 月均消费×6="
                               f"{spend * 6:,.2f} 元"))

    # 6. 资金沉淀异常（余额远超月消费，可能主账户在他行）
    if balance is not None and spend is not None and spend > 0 and balance / spend > 30:
        signals.append(_signal("idle_balance", "资金沉淀异常",
                               f"balance÷avg_monthly_spend={balance / spend:.2f} 倍（>30 倍）"))

    # 7. 信息不全
    missing_fields = []
    if is_missing(row.get("age")):
        missing_fields.append("age")
    if is_missing(row.get("city")):
        missing_fields.append("city")
    if missing_fields:
        signals.append(_signal("incomplete_info", "信息不全，影响判断",
                               "缺失字段：" + "、".join(missing_fields)))

    signals.sort(key=lambda s: s["priority"])
    return signals


def derived_numbers(row: pd.Series) -> list:
    """规则里用到、需要参与输出校验的派生数值"""
    numbers = []
    balance = numeric_value(row, "balance")
    spend = numeric_value(row, "avg_monthly_spend")
    if balance is not None and spend is not None and spend > 0:
        numbers.extend([spend * 6, balance / spend])
    return numbers


def top_signal(signals: list) -> dict:
    """取最需要关注的一条信号"""
    if not signals:
        return {"key": "none", "title": "未命中规则信号", "evidence": "12 个字段均在正常范围", "priority": 99}
    return signals[0]


if __name__ == "__main__":
    # 单独运行演示：抽查 3 个客户
    df = pd.read_csv("data/bank_customers.csv", encoding="utf-8-sig")
    for cid in ["C0004", "C0019", "C0035"]:
        row = df[df["customer_id"] == cid].iloc[0]
        print(f"\n{cid}（数据集标签：{row['risk_level']}）")
        for s in compute_signals(row):
            print(f"  - {s['title']}：{s['evidence']}")
