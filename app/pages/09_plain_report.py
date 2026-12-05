"""财报体检报告：普通人也能看懂的详细诊断，规则驱动 + 可选 AI 润色。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd
import streamlit as st

from theme import brand, badge
from storage.db import init_db, read_facts, connect
from pipeline.normalize import load_yaml
from metrics.engine import build_wide, add_yoy, compute, detect_anomalies
from metrics.health import score_all, grade
from ai.plain_report import build_report, DIMENSIONS, explain_metric

init_db()
CFG = load_yaml("metrics.yaml")
brand()
st.header("财报体检报告")
st.caption("用大白话把财报讲清楚：每个指标都告诉你「在问什么、和去年比如何、说明什么、打个比方」")

facts = read_facts()
if facts.empty:
    st.info("暂无数据，请先在「数据管理」采集")
    st.stop()

wide = compute(add_yoy(build_wide(facts)))
scored = score_all(wide)

c1, c2 = st.columns(2)
with c1:
    entity = st.selectbox("选择主体", sorted(wide["entity_id"].unique()))
with c2:
    sub = wide[wide["entity_id"] == entity].sort_values("period")
    period = st.selectbox("报告期", list(reversed(sub["period"].tolist())))

row = sub[sub["period"] == period].iloc[0]
sc = scored[(scored["entity_id"] == entity) & (scored["period"] == period)].iloc[0].to_dict()
scores = {k: v for k, v in sc.items() if k in DIMENSIONS or k == "总分"}
flags = {r["id"]: row.get(r["id"]) for r in CFG.get("anomalies", [])}

report = build_report(entity, period, row, scores, flags)

# 顶部结论卡
total = scores.get("总分")
if total is not None and total == total:
    g, gk = grade(total)
    st.markdown(f"### {badge(g, gk)}　综合得分 {total:.0f} / 100", unsafe_allow_html=True)
else:
    st.info("该报告期数据不足以生成完整体检报告")
    st.stop()

# 模式切换
mode = st.radio("阅读方式", ["完整报告（Markdown）", "逐项查看（卡片式）"], horizontal=True)

if mode == "完整报告（Markdown）":
    st.markdown("---")
    st.markdown(report)
else:
    st.markdown("---")
    st.subheader("一句话说清")
    from ai.plain_report import overall_summary
    st.markdown(overall_summary(row, scores, total))
    st.subheader("需要警惕的信号")
    from ai.plain_report import anomaly_section
    st.markdown(anomaly_section(row, flags))

    for dim, keys in DIMENSIONS.items():
        with st.expander(f"{dim}　（得分 {scores.get(dim, 0):.0f}）" if scores.get(dim) is not None else dim,
                         expanded=(dim == "盈利能力")):
            for k in keys:
                if k in row.index:
                    txt = explain_metric(k, row)
                    if txt:
                        st.markdown(txt)
                        st.markdown("---")

# AI 润色
st.divider()
st.subheader("让 AI 用更接地气的话再讲一遍")
st.caption("规则报告保证数字准确；AI 润色让语言更生动。可跳过。")
c1, c2 = st.columns([1, 2])
with c1:
    backend = st.radio("后端", ["ollama", "api"], format_func=lambda x: "本地 Ollama" if x == "ollama" else "API 代理", key="plain_backend")
with c2:
    model = st.text_input("模型名", value="qwen2.5:7b" if backend == "ollama" else "qwen-plus", key="plain_model")

if st.button("生成 AI 通俗解读", type="primary"):
    from ai.analyzer import review_plain
    metrics = {k: (float(row[k]) if k in row and pd.notna(row[k]) else None) for k in CFG["metrics"]}
    alerts = []
    for r in CFG.get("anomalies", []):
        if flags.get(r["id"]) == True:
            alerts.append(r["desc"])
    # 近 8 期历史，让 AI 能讲"变化的故事"
    hist_keys = ["period", "revenue", "net_income", "gross_margin", "net_margin", "roe",
                 "debt_ratio", "cash_quality", "revenue_yoy", "net_income_yoy"]
    history = sub.tail(8)[[c for c in hist_keys if c in sub.columns]].to_dict("records")

    with st.spinner("AI 正在详细解读（1500-2500 字，约需 1-3 分钟）..."):
        try:
            out = review_plain(entity, period, metrics, alerts, report,
                               backend=backend, model=model, history=history)
            st.markdown("---")
            st.markdown(out)
            conn = connect()
            conn.execute("INSERT OR REPLACE INTO ai_reviews(entity_id,period,model,content) VALUES(?,?,?,?)",
                         (entity, period, model + "-plain", out))
            conn.commit()
            conn.close()
        except Exception as e:
            st.error(f"生成失败: {e}")
            st.caption("本地 Ollama 需先安装并运行 `ollama pull qwen2.5:7b`")

# 导出
st.divider()
st.subheader("导出报告")
c1, c2 = st.columns(2)
with c1:
    st.download_button("下载 Markdown 报告", report.encode("utf-8"),
                       file_name=f"{entity}_{period}_体检报告.md", mime="text/markdown")
with c2:
    st.download_button("下载纯文本", report.replace("**", "").replace("#", "").encode("utf-8"),
                       file_name=f"{entity}_{period}_体检报告.txt", mime="text/plain")
