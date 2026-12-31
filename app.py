# -*- coding: utf-8 -*-
"""客户风险解读助手：把银行零售客户的结构化数据翻译成客户经理听得懂的业务语言。

启动：streamlit run app.py
"""
import json
import os
import re
from datetime import datetime

import pandas as pd
import streamlit as st

from core import batch, features, llm, prompt, schema, verify

DATA_PATH = os.path.join("data", "bank_customers.csv")
LOG_PATH = os.path.join("logs", "run_log.jsonl")
TAG_NOTE = "风险等级为数据集原有标签，非本工具判定结果"

CSS = """
<style>
.block-container {max-width: 1280px; padding-top: 1.4rem;}
.badge {display:inline-block; padding: 4px 14px; border-radius: 8px; font-weight: 700; font-size: 15px;}
.card {border: 1px solid #E2E1DC; border-radius: 10px; padding: 12px 16px; background:#FFFFFF;}
.signal {border-left: 4px solid #C53030; background:#FDF7F7; padding: 8px 12px; margin-bottom: 8px;
         border-radius: 6px; font-size: 14px;}
.muted {color:#6B6B6B; font-size: 13px;}
.small-title {font-size: 15px; font-weight: 700; margin-bottom: 6px;}
</style>
"""


@st.cache_data(show_spinner=False)
def load_data() -> pd.DataFrame:
    df = pd.read_csv(DATA_PATH, encoding="utf-8-sig", dtype={"customer_id": str})
    df["customer_id"] = df["customer_id"].str.strip()
    return df


def log_call(record: dict) -> None:
    """每次模型调用追加一行 JSON 日志"""
    os.makedirs("logs", exist_ok=True)
    record = {"时间戳": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), **record}
    with open(LOG_PATH, "a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")


def read_session_logs(start_index: int) -> list:
    if not os.path.exists(LOG_PATH):
        return []
    with open(LOG_PATH, encoding="utf-8") as f:
        lines = [line for line in f.read().splitlines() if line.strip()]
    return [json.loads(line) for line in lines[start_index:]]


def parse_sections(text: str) -> dict:
    """把模型输出切成三段；切不出来就整体放进第一段"""
    pattern = "|".join(prompt.SECTION_TITLES)
    parts = re.split(f"({pattern})", text or "")
    sections = {}
    current = None
    for part in parts:
        chunk = part.strip()
        if not chunk:
            continue
        if chunk in prompt.SECTION_TITLES:
            current = chunk
            sections[current] = ""
        elif current:
            sections[current] += chunk.lstrip("：: \n")
    if len(sections) < 3:
        return {prompt.SECTION_TITLES[0]: (text or "").strip(),
                prompt.SECTION_TITLES[1]: "", prompt.SECTION_TITLES[2]: ""}
    return sections


def offline_sections(row) -> dict:
    """离线模板解读：只用字段与规则信号拼装，不冒充模型输出"""
    signals = features.compute_signals(row)
    age = schema.display("age", row.get("age"))
    city = schema.display("city", row.get("city"))
    gender = schema.display("gender", row.get("gender"))
    if schema.is_missing(row.get("age")):
        head = "年龄未提供客户"
    else:
        gender_part = "" if schema.is_missing(row.get("gender")) else gender
        head = f"{age} 岁{gender_part}客户"
    balance_text = schema.display("balance", row.get("balance"))
    spend_text = schema.display("avg_monthly_spend", row.get("avg_monthly_spend"))
    summary = (
        f"{head}，所在城市 {city}，账户余额 {balance_text} 元，"
        f"月均消费 {spend_text} 元，"
        f"数据集标注风险等级为「{row.get('risk_level')}」。"
    )
    cause = "；".join(f"{s['title']}（{s['evidence']}）" for s in signals) if signals else \
        "12 个字段均未触发本地规则信号，数据本身没有明显异常项。"
    action_map = {
        "history_default": "先电话核实违约原因与当前还款能力，再决定是否压降额度。",
        "multi_overdue": "电话核实多次逾期的具体原因，并约定还款提醒方式。",
        "loan_with_overdue": "电话确认逾期是否已结清，必要时安排还款计划。",
        "thin_buffer": "建议降额观察，同时提示客户预留至少半年生活支出。",
        "idle_balance": "核实资金性质，判断是否为过桥资金或主账户在他行。",
        "new_high_density": "补充资料了解产品集中原因，避免过度授信。",
        "incomplete_info": "先补充资料，年龄或城市缺失会影响后续判断。",
    }
    action = action_map.get(signals[0]["key"], "按常规节奏维护，下一周期再复核。") if signals \
        else "按常规节奏维护，下一周期再复核。"
    return {
        prompt.SECTION_TITLES[0]: summary,
        prompt.SECTION_TITLES[1]: cause,
        prompt.SECTION_TITLES[2]: action,
    }


def sections_to_text(sections: dict) -> str:
    return "\n".join(f"{title}：{sections.get(title, '')}" for title in prompt.SECTION_TITLES)


def generate_reading(row) -> None:
    """点击「生成解读」：调模型或降级，做数字校验，写日志"""
    user_prompt = prompt.build_reading_prompt(row)
    result = llm.chat(user_prompt)

    if result["ok"]:
        sections = parse_sections(result["text"])
        raw = result["text"]
        source = f"模型 {result['model']}"
        offline = False
        error = ""
    else:
        sections = offline_sections(row)
        raw = sections_to_text(sections)
        source = "离线模板（未调用大模型）"
        offline = True
        error = result["error"]

    warnings = verify.check_numbers(raw, row)
    st.session_state.reading = {
        "cid": row["customer_id"],
        "sections": sections,
        "raw": raw,
        "source": source,
        "offline": offline,
        "elapsed_ms": result["elapsed_ms"],
        "warnings": warnings,
        "error": error,
    }
    st.session_state.followups = []

    log_call({
        "类型": "三段解读",
        "customer_id": row["customer_id"],
        "模型名": "离线模板" if offline else result["model"],
        "是否离线降级": offline,
        "输入提示词": user_prompt,
        "模型输出": raw,
        "耗时ms": result["elapsed_ms"],
        "校验告警条数": len(warnings),
        "校验告警": warnings,
        "错误信息": error,
    })


def generate_followup(row, question: str) -> None:
    """追问：上下文只含 12 个字段与本轮前述问答"""
    history = list(st.session_state.followups)
    user_prompt = prompt.build_followup_prompt(row, history, question)
    result = llm.chat(user_prompt, history=[])

    if result["ok"]:
        answer = result["text"].strip()
        source = f"模型 {result['model']}"
    else:
        answer = ("现有数据无法判断。当前处于离线模式，未调用大模型；"
                  "本工具的本地规则只能给出规则信号，不能回答额外问题。")
        source = "离线模式"
    warnings = verify.check_numbers(answer, row)

    st.session_state.followups.append({"role": "user", "content": question})
    st.session_state.followups.append({"role": "assistant", "content": answer,
                                       "source": source, "elapsed_ms": result["elapsed_ms"],
                                       "warnings": warnings})
    log_call({
        "类型": "追问",
        "customer_id": row["customer_id"],
        "模型名": "离线模板" if not result["ok"] else result["model"],
        "是否离线降级": not result["ok"],
        "输入提示词": user_prompt,
        "模型输出": answer,
        "耗时ms": result["elapsed_ms"],
        "校验告警条数": len(warnings),
        "校验告警": warnings,
        "错误信息": result["error"],
    })


def risk_badge(level: str) -> str:
    color = schema.RISK_COLORS.get(level, "#4A5568")
    bg = schema.RISK_BG.get(level, "#EDEDED")
    return f"<span class='badge' style='color:{color};background:{bg};'>{level}风险（数据集标签）</span>"


def apply_filters(df: pd.DataFrame) -> pd.DataFrame:
    """侧边栏筛选条件 -> 过滤后的数据"""
    with st.sidebar:
        st.markdown("**筛选条件**")
        cities = sorted(df["city"].dropna().unique().tolist())
        picked_cities = st.multiselect("城市", cities, default=cities)
        levels = ["低", "中", "高"]
        picked_levels = st.multiselect("风险等级（数据集标签）", levels, default=levels)
        overdue_min = st.slider("逾期次数下限", 0, int(df["overdue_count"].max()), 0)
        acc_max = int(df["account_age_months"].max())
        acc_range = st.slider("开户时长区间（月）", 0, acc_max, (0, acc_max))
        bal_max = float(df["balance"].max())
        bal_range = st.slider("余额区间（元）", 0.0, round(bal_max, 2), (0.0, round(bal_max, 2)), step=1000.0)
        loan_choice = st.selectbox("有无贷款", ["全部", "有贷款", "无贷款"])
        keyword = st.text_input("客户编号关键词", "")

    view = df.copy()
    if picked_cities:
        view = view[view["city"].isin(picked_cities)]
    if picked_levels:
        view = view[view["risk_level"].isin(picked_levels)]
    view = view[view["overdue_count"] >= overdue_min]
    view = view[view["account_age_months"].between(*acc_range)]
    view = view[view["balance"].between(*bal_range)]
    if loan_choice == "有贷款":
        view = view[view["loan_flag"] == 1]
    elif loan_choice == "无贷款":
        view = view[view["loan_flag"] == 0]
    if keyword.strip():
        view = view[view["customer_id"].str.contains(keyword.strip(), case=False, na=False)]
    return view


def screen_overview(df: pd.DataFrame, view: pd.DataFrame) -> None:
    st.subheader("① 客户筛选台")
    dist = df["risk_level"].value_counts().to_dict()
    c1, c2, c3 = st.columns(3)
    c1.metric("总客户数", f"{len(df)} 人")
    c2.metric("违约人数", f"{int((df['is_default'] == 1).sum())} 人")
    c3.metric("平均账户年龄", f"{df['account_age_months'].mean():.1f} 月")
    st.markdown(
        f"<div class='muted'>风险等级分布（数据集标签）：低 {dist.get('低', 0)} 人 / "
        f"中 {dist.get('中', 0)} 人 / 高 {dist.get('高', 0)} 人 ｜ {TAG_NOTE}</div>",
        unsafe_allow_html=True,
    )
    st.caption(f"当前筛选命中 {len(view)} 位客户")

    if view.empty:
        st.warning("当前筛选条件下没有客户，请放宽条件。")
        return

    table = view[schema.TABLE_COLUMNS].copy()
    styled = (table.style
              .map(lambda v: f"background-color:{schema.RISK_BG.get(v, '#fff')};"
                             f"color:{schema.RISK_COLORS.get(v, '#000')};font-weight:700",
                   subset=["risk_level"])
              .format({"balance": "{:,.2f}", "avg_monthly_spend": "{:,.2f}"}))
    st.dataframe(styled, hide_index=True, use_container_width=True, height=420)

    cid = st.selectbox("选择一个客户查看解读", view["customer_id"].tolist(), index=0)
    if st.button("查看该客户风险解读", type="primary"):
        st.session_state.cid = cid
        st.session_state.reading = None
        st.session_state.followups = []
        st.session_state.page = "② 单客户风险解读"
        st.rerun()


def screen_detail(df: pd.DataFrame) -> None:
    st.subheader("② 单客户风险解读卡")
    cid = st.session_state.get("cid")
    if not cid:
        st.info("请先在「① 客户筛选台」选择一位客户。")
        return
    row = df[df["customer_id"] == cid].iloc[0]

    reading = st.session_state.get("reading")
    summary = "点击下方「生成解读」后，这里显示一句话画像。"
    if reading and reading["cid"] == cid:
        first = reading["sections"].get(prompt.SECTION_TITLES[0], "").strip()
        summary = first or summary

    st.markdown(
        f"<div class='card'><span style='font-size:20px;font-weight:700;'>{cid}</span>　"
        f"{risk_badge(row['risk_level'])}<br/>"
        f"<span class='muted' style='display:inline-block;margin-top:6px;'>{TAG_NOTE}</span><br/>"
        f"<span style='font-size:15px;'>{summary}</span></div>",
        unsafe_allow_html=True,
    )

    left, right = st.columns([0.52, 0.48], gap="large")
    with left:
        st.markdown("<div class='small-title'>数据事实</div>", unsafe_allow_html=True)
        for group in schema.fact_rows(row):
            cols = st.columns(4)
            for col, (label, value, unit) in zip(cols, group):
                col.markdown(f"<div class='muted'>{label}</div>"
                             f"<div style='font-size:15px;font-weight:600;'>{value}"
                             f"<span class='muted'> {unit}</span></div>", unsafe_allow_html=True)
        st.caption("缺失字段一律显示「未提供」，未做任何填充。")

    with right:
        signals = features.compute_signals(row)
        st.markdown("<div class='small-title'>系统自动标注的风险信号</div>", unsafe_allow_html=True)
        if signals:
            for s in signals:
                st.markdown(f"<div class='signal'><b>{s['title']}</b><br/>"
                            f"<span class='muted'>触发证据：{s['evidence']}</span></div>",
                            unsafe_allow_html=True)
        else:
            st.markdown("<div class='muted'>未命中本地规则信号。</div>", unsafe_allow_html=True)
        st.caption("以上信号仅为提示，不改变数据集的风险等级，也不输出新评级。")

    st.divider()
    st.markdown("<div class='small-title'>AI 业务解读</div>", unsafe_allow_html=True)
    if st.button("生成解读", type="primary"):
        with st.spinner("正在生成解读…"):
            generate_reading(row)
        st.rerun()

    reading = st.session_state.get("reading")
    if reading and reading["cid"] == cid:
        for title in prompt.SECTION_TITLES:
            st.markdown(f"**{title}**")
            st.markdown(f"<div class='card'>{reading['sections'].get(title, '')}</div>",
                        unsafe_allow_html=True)
        st.markdown(
            f"<div class='muted'>来源：{reading['source']} ｜ 耗时 {reading['elapsed_ms']} ms"
            + (f" ｜ 降级原因：{reading['error']}" if reading["error"] else "") + "</div>",
            unsafe_allow_html=True,
        )
        if reading["warnings"]:
            st.warning("以下数字未在原始数据中找到，请人工核对：" + "、".join(reading["warnings"]))

        st.markdown("**追问**")
        question = st.text_input("围绕这位客户继续提问（例如：为什么提示现金缓冲不足？）",
                                 key=f"q_{cid}")
        if st.button("发送") and question.strip():
            with st.spinner("正在回答…"):
                generate_followup(row, question.strip())
            st.rerun()

        for item in st.session_state.get("followups", []):
            if item["role"] == "user":
                st.markdown(f"<div class='muted'>客户经理：{item['content']}</div>",
                            unsafe_allow_html=True)
            else:
                st.markdown(f"<div class='card'>{item['content']}</div>", unsafe_allow_html=True)
                st.markdown(f"<div class='muted'>来源：{item['source']} ｜ 耗时 {item['elapsed_ms']} ms</div>",
                            unsafe_allow_html=True)
                if item["warnings"]:
                    st.warning("以下数字未在原始数据中找到，请人工核对：" + "、".join(item["warnings"]))


def screen_batch(view: pd.DataFrame) -> None:
    st.subheader("③ 批量行动清单")
    if view.empty:
        st.warning("当前筛选条件下没有客户，请先放宽筛选。")
        return

    ids = view["customer_id"].tolist()
    if st.button("全选当前筛选（上限 30）"):
        st.session_state["picked"] = ids[:30]

    # 保证已选客户仍在当前筛选结果里，且不超过 30 个
    kept = [c for c in st.session_state.get("picked", ids[:5]) if c in ids][:30]
    st.session_state["picked"] = kept or ids[:1]
    picked = st.multiselect("勾选客户（最多 30 个）", ids, key="picked")
    if len(picked) > 30:
        st.warning("最多 30 个，已截取前 30 个。")
        picked = picked[:30]

    if st.button("生成跟进清单", type="primary") and picked:
        cl = batch.build_checklist(view[view["customer_id"].isin(picked)])
        st.session_state.checklist = cl

    checklist = st.session_state.get("checklist")
    if checklist is not None and not checklist.empty:
        st.dataframe(
            checklist, hide_index=True, use_container_width=True,
            column_config={
                "客户ID": st.column_config.TextColumn(width="small"),
                "风险等级": st.column_config.TextColumn(width="small"),
                "最需关注信号": st.column_config.TextColumn(width="medium"),
                "建议动作": st.column_config.TextColumn(width="small"),
                "动作原因": st.column_config.TextColumn(width="large"),
            },
        )
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        c1, c2 = st.columns(2)
        c1.download_button("导出 Markdown", batch.to_markdown(checklist, stamp),
                           file_name=f"跟进清单_{stamp}.md", mime="text/markdown")
        c2.download_button("导出 CSV", batch.to_csv_bytes(checklist),
                           file_name=f"跟进清单_{stamp}.csv", mime="text/csv")


def export_log_markdown(start_index: int) -> str:
    records = read_session_logs(start_index)
    lines = ["# 本次运行记录", ""]
    for i, rec in enumerate(records, start=1):
        lines.append(f"## 第 {i} 次调用 · {rec.get('时间戳', '')} · {rec.get('customer_id', '')}")
        lines.append(f"- 类型：{rec.get('类型', '')}")
        lines.append(f"- 模型：{rec.get('模型名', '')}　离线降级：{'是' if rec.get('是否离线降级') else '否'}"
                     f"　耗时：{rec.get('耗时ms', 0)} ms　校验告警：{rec.get('校验告警条数', 0)} 条")
        lines.append("")
        lines.append("**输入提示词**")
        lines.append("```text")
        lines.append(rec.get("输入提示词", ""))
        lines.append("```")
        lines.append("**模型输出**")
        lines.append("```text")
        lines.append(rec.get("模型输出", ""))
        lines.append("```")
        lines.append("")
    return "\n".join(lines)


def main():
    st.set_page_config(page_title="客户风险解读助手", layout="wide")
    st.markdown(CSS, unsafe_allow_html=True)
    st.title("客户风险解读助手")
    st.caption("把结构化客户数据翻译成客户经理看得懂的业务语言 ｜ 课程期末大作业")

    ss = st.session_state
    ss.setdefault("page", "① 客户筛选台")
    ss.setdefault("cid", None)
    ss.setdefault("reading", None)
    ss.setdefault("followups", [])
    ss.setdefault("checklist", None)
    ss.setdefault("log_start", len(read_session_logs_all()))

    if llm.is_offline():
        st.warning("当前为离线模式，未调用大模型。页面中的解读由本地规则模板生成，仅供演示。")
    else:
        st.info(f"模型已就绪：{llm.model_name()} ｜ 接口：{llm.base_url()}")

    with st.sidebar:
        st.markdown("### 页面")
        ss.page = st.radio("导航", ["① 客户筛选台", "② 单客户风险解读", "③ 批量行动清单"],
                           index=["① 客户筛选台", "② 单客户风险解读", "③ 批量行动清单"].index(ss.page),
                           label_visibility="collapsed")

    df = load_data()
    view = apply_filters(df)

    with st.sidebar:
        st.divider()
        st.download_button("导出本次运行记录（Markdown）",
                           export_log_markdown(ss.log_start),
                           file_name=f"运行记录_{datetime.now().strftime('%Y%m%d_%H%M%S')}.md",
                           mime="text/markdown")
        st.caption("运行日志：logs/run_log.jsonl")

    if ss.page == "① 客户筛选台":
        screen_overview(df, view)
    elif ss.page == "② 单客户风险解读":
        screen_detail(df)
    else:
        screen_batch(view)


def read_session_logs_all() -> list:
    if not os.path.exists(LOG_PATH):
        return []
    with open(LOG_PATH, encoding="utf-8") as f:
        return [line for line in f.read().splitlines() if line.strip()]


if __name__ == "__main__":
    main()
