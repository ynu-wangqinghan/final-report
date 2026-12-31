# -*- coding: utf-8 -*-
"""第 2、3、4 件任务：k-均值聚类、聚类结果可视化、分群报告

数据源：bank_customers.csv（200 行客户画像），金额统一换算为万元。
2. 仅用「月均消费 spend_wan」与「账户余额 balance_wan」两列做 KMeans（k=3，random_state=42），
   簇编号写回数据框；customer_id 只作标识，不进入模型。
3. 画出与图 1 同坐标轴的聚类散点图，星形标记簇中心并标注人数，保存 outputs/03_clustered_scatter.png。
4. 统计各簇画像，生成中文报告 generated/mall_report.md，末尾一句话给每群起业务名字。
运行结束后在终端输出三个验证问题的答案。
"""
import os

import matplotlib
import pandas as pd
from matplotlib import font_manager
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler

matplotlib.use("Agg")  # 无界面环境下也能正常保存图片
import matplotlib.pyplot as plt  # noqa: E402

# ---------------------------------------------------------------- 全局配置
DATA_PATH = "bank_customers.csv"
OUT_DIR = "outputs"
GEN_DIR = "generated"
REPORT_PATH = os.path.join(GEN_DIR, "mall_report.md")

RANDOM_STATE = 42                  # 全局统一随机种子
K = 3                              # 题目指定簇数
FEATURES = ["spend_wan", "balance_wan"]   # 模型只用这两列，customer_id 不参与建模

CLUSTER_COLORS = ["#E45756", "#4C78A8", "#54A24B"]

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
    df["balance_wan"] = df["balance"] / 10000
    df["spend_wan"] = df["avg_monthly_spend"] / 10000
    return df


def build_cluster_table(df: pd.DataFrame) -> pd.DataFrame:
    """按簇统计人数、占比与各指标均值"""
    table = df.groupby("cluster").agg(
        人数=("customer_id", "count"),
        平均年龄=("age", "mean"),
        平均月消费=("spend_wan", "mean"),
        平均余额=("balance_wan", "mean"),
        平均产品数=("product_count", "mean"),
    )
    table["占比"] = table["人数"] / table["人数"].sum()
    table = table.round({"平均年龄": 1, "平均月消费": 4, "平均余额": 2,
                         "平均产品数": 2, "占比": 4})
    table["占比(text)"] = (table["占比"] * 100).round(1).astype(str) + "%"
    return table


def name_clusters(table: pd.DataFrame) -> dict:
    """按「余额高低 + 消费强弱」给每群起业务名字，规则透明可复现"""
    order = table["平均余额"].sort_values(ascending=False).index.tolist()
    rest = order[1:]
    hi_spend = max(rest, key=lambda k: table.loc[k, "平均月消费"])   # 剩余两群里消费更强的
    low_spend = [k for k in rest if k != hi_spend][0]
    return {order[0]: "高净值财富客群", hi_spend: "高频消费客群", low_spend: "大众基础客群"}


def describe_cluster(row: pd.Series, name: str) -> str:
    """把一簇的统计数字翻译成一段中文画像"""
    return (
        f"该群共 {int(row['人数'])} 人（占 {row['占比(text)']}），平均年龄 {row['平均年龄']:.1f} 岁，"
        f"月均消费 {row['平均月消费']:.4f} 万元，平均账户余额 {row['平均余额']:.2f} 万元，"
        f"平均持有 {row['平均产品数']:.2f} 个产品，可命名为「{name}」。"
    )


def plot_clusters(df: pd.DataFrame, centers, table: pd.DataFrame):
    """聚类散点图：坐标轴与图 1 一致，星形标中心，标注人数"""
    fig, ax = plt.subplots(figsize=(10, 7), dpi=150)

    for k in sorted(df["cluster"].unique()):
        sub = df[df["cluster"] == k]
        # 点大小仍用年龄映射，与第 1 张图保持同一视觉逻辑（缺失年龄用中位数补齐）
        age_filled = sub["age"].fillna(df["age"].median())
        ax.scatter(sub["spend_wan"], sub["balance_wan"], s=age_filled * 2.0,
                   c=CLUSTER_COLORS[k % len(CLUSTER_COLORS)], alpha=0.6,
                   edgecolors="white", linewidths=0.6,
                   label=f"簇 {k}（{len(sub)} 人）")

    # 簇中心：大星形标记（已反标准化回万元单位）
    ax.scatter(centers[:, 0], centers[:, 1], marker="*", s=650, c="#F2C14E",
               edgecolors="black", linewidths=1.2, zorder=5, label="簇中心")

    # 在每个簇中心旁标注该簇人数
    for k in sorted(df["cluster"].unique()):
        cx, cy = centers[k]
        ax.annotate(f"簇 {k}：{int(table.loc[k, '人数'])} 人",
                    xy=(cx, cy), xytext=(8, 10), textcoords="offset points",
                    fontsize=11, fontweight="bold",
                    bbox=dict(boxstyle="round,pad=0.3", fc="white", ec="#999999", alpha=0.85))

    ax.set_title("客户分群结果（KMeans，k=3，特征：月均消费与账户余额）", fontsize=15, pad=12)
    ax.set_xlabel("月均消费（万元）", fontsize=12)
    ax.set_ylabel("账户平均余额（万元）", fontsize=12)
    ax.grid(alpha=0.25, linestyle="--")
    ax.legend(title="簇与人数", loc="upper left", frameon=True)

    # 两图使用同一份数据且未手动设置范围，matplotlib 自动范围一致，坐标轴自然对齐
    fig.tight_layout()
    out_file = os.path.join(OUT_DIR, "03_clustered_scatter.png")
    fig.savefig(out_file, dpi=150)
    plt.close(fig)
    print(f"[输出] 聚类散点图已保存：{out_file}")


def write_report(df: pd.DataFrame, table: pd.DataFrame, names: dict):
    """生成中文分群报告"""
    lines = [
        "# 零售银行客户分群分析报告",
        "",
        "## 一、数据与方法",
        "",
        f"- 数据：`bank_customers.csv`，共 {len(df)} 位客户、12 个原始字段"
        "（另有 2 列万元换算列）。",
        "- 特征：`avg_monthly_spend`（月均消费，元→万元）与 `balance`（账户余额，元→万元）两列；"
        "`customer_id` 只作标识，不进入模型。",
        "- 预处理：两列量纲差异大（消费约 0-3 万元，余额约 0-50 万元），"
        "先做标准化再聚类，避免聚类结果被余额单方面主导；簇中心已反标准化回万元。",
        f"- 方法：KMeans 聚类，k 固定为 {K}，`random_state={RANDOM_STATE}`，`n_init=10`。",
        "- 图表：`outputs/01_raw_scatter.png`（初始散点）、`outputs/03_clustered_scatter.png`（聚类结果）。",
        "",
        "## 二、分群规模与画像",
        "",
        "| 簇 | 业务名字 | 人数 | 占比 | 平均年龄(岁) | 平均月消费(万元) | 平均余额(万元) | 平均产品数(个) |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    order = table["平均余额"].sort_values(ascending=False).index.tolist()
    for k in order:
        row = table.loc[k]
        lines.append(
            f"| 簇 {k} | {names[k]} | {int(row['人数'])} | {row['占比(text)']} | "
            f"{row['平均年龄']:.1f} | {row['平均月消费']:.4f} | {row['平均余额']:.2f} | "
            f"{row['平均产品数']:.2f} |"
        )

    lines += ["", "## 三、逐群解读", ""]
    for k in order:
        lines.append(f"**簇 {k}（{names[k]}）**：{describe_cluster(table.loc[k], names[k])}")
        lines.append("")

    lines += [
        "## 四、经营建议",
        "",
    ]
    advice = {
        "高净值财富客群": "以财富管理为主线，配置专属理财顾问、定期检视资产配置，重点防止资金外流。",
        "高频消费客群": "以消费信贷与分期为抓手，叠加消费返现权益，把高频交易沉淀为存款与理财资产。",
        "大众基础客群": "以代发、小额理财、费用减免等权益切入，先做客户黏性，再谈资产提升。",
    }
    for k in order:
        lines.append(f"- **{names[k]}**（平均余额 {table.loc[k, '平均余额']:.2f} 万元）：{advice[names[k]]}")
    lines += [
        "",
        "## 五、局限与下一步",
        "",
        "- 仅用消费与余额两维特征，未纳入交易频次、产品结构、逾期表现，客群刻画偏粗；",
        "- k=3 为题目指定值，未做肘部法或轮廓系数校验，簇数是否最优还需比较；",
        "- 年龄存在缺失（图表中用中位数补齐仅影响点大小，统计时按有效值计算）；",
        "- 下一步可加入轮廓系数评估、多特征聚类，并与 `risk_level`、`loan_flag` 做交叉验证。",
        "",
        "## 六、客群命名（一句话结论）",
        "",
    ]
    closing = {
        "高净值财富客群": "余额最高、持有多产品，是贡献度最高的核心客群。",
        "高频消费客群": "消费最强但余额偏低，支付活跃而资产沉淀不足，是消费金融的重点对象。",
        "大众基础客群": "消费与余额双低、产品数最少，以价格敏感型大众客户为主。",
    }
    for k in order:
        lines.append(f"- {names[k]}：{closing[names[k]]}")
    lines.append("")
    os.makedirs(GEN_DIR, exist_ok=True)
    with open(REPORT_PATH, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print(f"[输出] 分群报告已保存：{REPORT_PATH}")


def main():
    ensure_dirs()
    setup_chinese_font()

    df = load_customers()
    print(f"\n[数据] 读取 {DATA_PATH}：{df.shape[0]} 行 × {df.shape[1]} 列（含 2 列万元换算）")

    # ------------------------------------------------------------ 2. KMeans 聚类
    X = df[FEATURES]                          # 只用两列特征，customer_id 不进入模型
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)

    model = KMeans(n_clusters=K, random_state=RANDOM_STATE, n_init=10)
    model.fit(X_scaled)
    df["cluster"] = model.labels_             # 簇编号写回数据框

    # 簇中心反标准化回万元，便于画图与业务解读
    centers = scaler.inverse_transform(model.cluster_centers_)

    print("\n===== 2. 聚类完成 =====")
    for k in range(K):
        cx, cy = centers[k]
        print(f"  簇 {k}：中心 =（月均消费 {cx:.4f} 万元，余额 {cy:.2f} 万元），"
              f"人数 = {int((df['cluster'] == k).sum())}")

    # ------------------------------------------------------------ 3. 结果可视化
    table = build_cluster_table(df)
    names = name_clusters(table)
    plot_clusters(df, centers, table)

    # ------------------------------------------------------------ 4. 分群报告
    print("\n===== 4. 分群画像 =====")
    print(table[["人数", "占比(text)", "平均年龄", "平均月消费", "平均余额", "平均产品数"]].to_string())
    write_report(df, table, names)

    # ------------------------------------------------------------ 终端验证答案
    print("\n===== 验证问题答案 =====")
    print("① 初始散点图上肉眼大约能看到几块？答：3 块——上方高余额区、左下低消费低余额区、右下高消费低余额区。")
    counts = df["cluster"].value_counts().sort_index()
    count_text = "，".join(f"簇 {k} {int(n)} 人" for k, n in counts.items())
    print(f"② 3 个簇各有多少人？答：{count_text}（合计 {int(counts.sum())} 人）。")
    name_text = "，".join(f"簇 {k} →「{names[k]}」" for k in sorted(names))
    print(f"③ 每一群的业务名字是什么？答：{name_text}。")


if __name__ == "__main__":
    main()
