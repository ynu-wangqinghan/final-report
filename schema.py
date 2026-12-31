# -*- coding: utf-8 -*-
"""字段口径：中文名、单位、缺失处理与展示格式。

约定：
- 缺失一律显示「未提供」，任何位置都不得用 0 或均值静默填充后当真实值展示；
- 金额单位为元，展示保留两位小数并加千分位；
- loan_flag / is_default 用 1/0 展示，并附中文含义。
"""
import pandas as pd

MISSING = "未提供"

# (字段名, 中文名, 单位)
FIELD_SPECS = [
    ("customer_id", "客户编号", "—"),
    ("age", "年龄", "岁"),
    ("gender", "性别", "—"),
    ("city", "城市", "—"),
    ("account_age_months", "开户时长", "月"),
    ("product_count", "持有产品数", "个"),
    ("balance", "账户余额", "元"),
    ("avg_monthly_spend", "月均消费", "元"),
    ("loan_flag", "有无贷款", "1/0"),
    ("overdue_count", "逾期次数", "次"),
    ("is_default", "是否违约", "1/0"),
    ("risk_level", "风险等级", "标签"),
]

FIELD_LABEL = {key: label for key, label, _ in FIELD_SPECS}
FIELD_UNIT = {key: unit for key, _, unit in FIELD_SPECS}

# 屏幕 1 表格固定列顺序（不含 gender）
TABLE_COLUMNS = [
    "customer_id", "age", "city", "account_age_months", "product_count",
    "balance", "avg_monthly_spend", "loan_flag", "overdue_count",
    "is_default", "risk_level",
]

# 屏幕 2「数据事实」的三组分列
FACT_GROUPS = [
    ["customer_id", "age", "gender", "city"],
    ["account_age_months", "product_count", "balance", "avg_monthly_spend"],
    ["loan_flag", "overdue_count", "is_default", "risk_level"],
]

RISK_COLORS = {"低": "#1B7F3B", "中": "#B7791F", "高": "#C53030"}
RISK_BG = {"低": "#E6F6EA", "中": "#FFF4D6", "高": "#FDE8E8"}


def is_missing(value) -> bool:
    """统一缺失判断：None、NaN、空字符串都算缺失"""
    if value is None:
        return True
    if isinstance(value, str):
        return not value.strip()
    try:
        return bool(pd.isna(value))
    except (TypeError, ValueError):
        return False


def fmt_money(value) -> str:
    """金额：两位小数 + 千分位"""
    return f"{float(value):,.2f}"


def display(field: str, value) -> str:
    """把一个字段值转成给客户经理看的中文展示文本"""
    if is_missing(value):
        return MISSING

    if field in ("balance", "avg_monthly_spend"):
        return fmt_money(value)
    if field in ("age", "account_age_months", "product_count", "overdue_count"):
        return str(int(float(value)))
    if field == "loan_flag":
        return "1（有贷款）" if int(float(value)) == 1 else "0（无贷款）"
    if field == "is_default":
        return "1（已违约）" if int(float(value)) == 1 else "0（未违约）"
    return str(value).strip()


def fact_rows(row: pd.Series):
    """返回三组「数据事实」行：每组 4 条 (中文名, 展示值, 单位)"""
    groups = []
    for group in FACT_GROUPS:
        rows = []
        for field in group:
            rows.append((FIELD_LABEL[field], display(field, row.get(field)), FIELD_UNIT[field]))
        groups.append(rows)
    return groups


def numeric_value(row: pd.Series, field: str):
    """取数值型字段的原始数值，缺失返回 None（不填充）"""
    if field not in row or is_missing(row.get(field)):
        return None
    try:
        return float(row.get(field))
    except (TypeError, ValueError):
        return None
