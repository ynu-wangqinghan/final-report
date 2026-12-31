# -*- coding: utf-8 -*-
"""第 1 件任务：数据初检与初始可视化

数据源：bank_customers.csv（200 行，12 列，字段为客户画像）。
打印行列数、各列缺失值、数值列基本统计；
绘制「月均消费-账户余额」散点图（点大小 = 年龄），保存到 outputs/01_raw_scatter.png。
金额统一换算为万元，便于与余额同轴比较。
"""
import os

import matplotlib
import pandas as pd
from matplotlib import font_manager

matplotlib.use("Agg")  # 无界面环境下也能正常保存图片
import matplotlib.pyplot as plt  # noqa: E402

# ---------------------------------------------------------------- 全局配置
DATA_PATH = "bank_customers.csv"
OUT_DIR = "outputs"
GEN_DIR = "generated"

# 题目指定字体优先，找不到时回退到 Windows 常见中文字体，保证中文不出现方块
FONT_CANDIDATES = ["Songti SC", "STHeiti", "PingFang SC", "Microsoft YaHei", "SimHei", "KaiTi"]


def setup_chinese_font():
    """按候选顺序挑选本机已安装的中文字体"""
    installed = {f.name for f in font_manager.fontManager.ttflist}
    for name in FONT_CANDIDATES:
        if name in installed:
            plt.rcParams["font.sans-serif"] = [name]
            plt.rcParams["axes.unicode_minus"] = False
            print(f"[配置] 中文图表字体：{name}")
            return name
    plt.rcParams["axes.unicode_minus"] = False
    print("[配置] 未找到候选中文字体，中文可能显示为方块")
    return None


def ensure_dirs():
    """自动创建需要的文件夹"""
    for d in ("data", OUT_DIR, GEN_DIR):
        os.makedirs(d, exist_ok=True)


def load_customers() -> pd.DataFrame:
    """读取客户数据，并把金额字段由元换算成万元"""
    df = pd.read_csv(DATA_PATH, encoding="utf-8-sig")
    df["balance_wan"] = df["balance"] / 10000          # 账户平均余额（万元）
    df["spend_wan"] = df["avg_monthly_spend"] / 10000  # 月均消费（万元）
    return df


def main():
    ensure_dirs()
    setup_chinese_font()

    # ------------------------------------------------------------ 读取与初检
    df = load_customers()

    print("\n===== 1. 数据初检 =====")
    print(f"行列数：{df.shape[0]} 行 × {df.shape[1]} 列（含新增的万元换算列）")
    print(f"原始字段：{list(pd.read_csv(DATA_PATH, encoding='utf-8-sig').columns)}")

    print("\n各列缺失值：")
    print(df.isna().sum().to_string())

    numeric_cols = ["age", "avg_monthly_spend", "balance", "product_count"]
    print("\n数值列基本统计（原始单位：元 / 岁 / 个）：")
    print(df[numeric_cols].describe().round(2).to_string())

    print("\n分类列取值分布：")
    for col in ["gender", "city", "risk_level"]:
        print(f"  {col}：{df[col].value_counts(dropna=False).to_dict()}")

    # ------------------------------------------------------------ 初始散点图
    fig, ax = plt.subplots(figsize=(10, 7), dpi=150)

    # 点大小用年龄映射（缺失年龄用中位数补齐，仅用于控制点的大小）
    age_filled = df["age"].fillna(df["age"].median())
    sizes = age_filled * 2.0
    ax.scatter(df["spend_wan"], df["balance_wan"], s=sizes, c="#4C78A8",
               alpha=0.55, edgecolors="white", linewidths=0.6)

    ax.set_title("客户月均消费与账户余额分布（点大小 = 年龄）", fontsize=15, pad=12)
    ax.set_xlabel("月均消费（万元）", fontsize=12)
    ax.set_ylabel("账户平均余额（万元）", fontsize=12)
    ax.grid(alpha=0.25, linestyle="--")

    # 图例：用两个固定大小的空点示意年龄映射关系
    for age_ref in (25, 55):
        ax.scatter([], [], s=age_ref * 2.0, c="#4C78A8", alpha=0.55,
                   edgecolors="white", label=f"年龄 {age_ref} 岁")
    ax.legend(title="点大小说明", loc="upper left", frameon=True)

    fig.tight_layout()
    out_file = os.path.join(OUT_DIR, "01_raw_scatter.png")
    fig.savefig(out_file, dpi=150)
    plt.close(fig)
    print(f"\n[输出] 初始散点图已保存：{out_file}")

    print("\n肉眼观察：月均消费-余额平面上大致分成 3 块——上方高余额区，"
          "下半层又按消费分成左低右高两块；消费自左向右递增，没有明显的断层。")


if __name__ == "__main__":
    main()
