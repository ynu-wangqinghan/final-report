# -*- coding: utf-8 -*-
"""输出可信度校验：模型回答里的数字必须能在原始数据里找到。

允许集合 = 该客户 12 个字段的数值 + 本地规则派生数值（如余额÷月均消费的倍数）
         + 0-24 的结构性小整数（如"三段""2-4 句"这类表述）。
集合外的数字会被收集，界面用黄色提示条提醒人工核对，并写入运行日志。
"""
import os
import re
import sys

# 允许直接 python core/verify.py 单独运行
if __package__ in (None, ""):
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core import features, schema  # noqa: E402

NUMBER_PATTERN = re.compile(r"-?\d[\d,]*(?:\.\d+)?")
STRUCTURAL_MAX = 24          # 允许出现的结构性小整数上限（段数、句数、月份等）
EPS = 1e-6


def extract_numbers(text: str) -> list:
    """提取文本中出现的全部数字（原始写法）"""
    return [m.group(0) for m in NUMBER_PATTERN.finditer(text or "")]


def _to_float(raw: str):
    try:
        return float(raw.replace(",", ""))
    except ValueError:
        return None


def allowed_numbers(row, signals=None) -> set:
    """构造该客户允许出现的数字集合"""
    allowed = set()
    for field, _, _ in schema.FIELD_SPECS:
        value = schema.numeric_value(row, field)
        if value is not None:
            allowed.add(round(value, 2))
    for value in features.derived_numbers(row):
        allowed.add(round(float(value), 2))
    for small in range(0, STRUCTURAL_MAX + 1):
        allowed.add(float(small))
    return allowed


def check_numbers(text: str, row, signals=None) -> list:
    """返回未在原始数据中找到的数字（去重，保持出现顺序）"""
    allowed = allowed_numbers(row, signals)
    suspicious = []
    for raw in extract_numbers(text):
        value = _to_float(raw)
        if value is None:
            continue
        if any(abs(value - candidate) < EPS for candidate in allowed):
            continue
        if raw not in suspicious:
            suspicious.append(raw)
    return suspicious


def demo() -> None:
    """自测：人为构造一句带错误数字的解读，验证能否被抓到"""
    import pandas as pd

    df = pd.read_csv("data/bank_customers.csv", encoding="utf-8-sig")
    row = df[df["customer_id"] == "C0035"].iloc[0]
    fake = ("一句话画像：该客户 61 岁，余额 999,999.99 元，逾期 4 次。\n"
            "风险从哪来：历史违约记录明确。")
    found = check_numbers(fake, row)
    print("人为构造的错误数字：999,999.99")
    print("校验抓到的可疑数字：", found)


if __name__ == "__main__":
    demo()
