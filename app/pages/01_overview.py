"""总览页：主体选择 + 一句话诊断 + 核心指标 + 健康分 + 内置模型快览 + 趋势 + 预警。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd
import streamlit as st
import plotly.graph_objects as go

from theme import (inject_css_v2, hero, dash_row, section, verdict, score_bar,
                   brand, panel, company_card, style_plot, fmt_pct, fmt_money, fmt_num,
                   UP, DOWN, ACCENT, TEAL, AMBER)
from storage.db import init_db, read_facts, read_profile, upsert_profile
from collectors import company
from pipeline.normalize import load_yaml
from metrics.engine import build_wide, add_yoy, compute, detect_anomalies
from metrics.health import score_all, grade
from metrics.model import diagnose

init_db()
CFG = load_yaml("metrics.yaml")
inject_css_v2()
brand()

facts = read_facts()
if facts.empty:
    st.info("数据库还是空的。先去「数据管理」抓取 A 股/港股数据，或导入自有财务 Excel，回来就能看到分析。")
    if st.button("→ 去数据管理采集数据", type="primary", key="ov_goto_data"):
        st.switch_page("app/pages/02_data.py")
    st.stop()

wide = compute(add_yoy(build_wide(facts)))

# ---------- 主体选择 ----------
c1, c2 = st.columns([2, 1])
entities = sorted(wide["entity_id"].unique())
entity_labels = {}
for eid in entities:
    p = read_profile(eid)
    entity_labels[eid] = f"{p['name']}（{eid}）" if p and p.get("name") else eid
with c1:
    picked_label = st.selectbox("选择主体", [entity_labels[e] for e in entities], key="ov_entity_label")
    entity = next(e for e in entities if entity_labels[e] == picked_label)
with c2:
    sub_all = wide[wide["entity_id"] == entity].sort_values("period")
    periods = sub_all["period"].tolist()
    period = st.selectbox("报告期", list(reversed(periods)), key="ov_period")

row = sub_all[sub_all["period"] == period].iloc[0]
annual = sub_all[sub_all["period"].str.endswith("12-31")]

# ---------- 公司档案 ----------
source = facts.loc[facts["entity_id"] == entity, "source"].iloc[0] if "source" in facts.columns else ""
market = "hk_share" if source == "hk_share" else "a_share" if source == "a_share" else None
prof = read_profile(entity)
if market and (not prof or not prof.get("summary")):
    with st.spinner("正在补全公司档案…"):
        prof = company.fetch_profile(entity, market)
        upsert_profile(prof)
        prof = read_profile(entity)

# ---------- 顶部标题 ----------
display_name = prof["name"] if prof and prof.get("name") else entity
hero(f"{display_name} · {period} 财报总览", "先认识公司，再看数字 · 数据驱动，无需外部 AI")

# ---------- 公司名片：先讲清楚这家公司是做什么的 ----------
if prof:
    panel("先认识这家公司", "业务与基本情况 · 看懂数字之前先看懂生意")
    company_card(prof)

def _dir(key):
    v = row.get(f"{key}__yoy_diff")
    return "up" if (v is not None and pd.notna(v) and v >= 0) else "down"

def _yoy(key):
    return fmt_pct(row.get(f"{key}_yoy"))

# ---------- 一句话诊断（内置模型） ----------
d = diagnose(entity, period, row, annual)
eq, risk, growth = d["earnings_quality"], d["risk"], d["growth"]
scored = score_all(sub_all)
sc = scored[scored["period"] == period].iloc[0]
total = sc["total"] if "total" in sc.index else sc.get("总分")
g, gk = grade(total) if total is not None and pd.notna(total) else ("—", "info")

es = eq["score"] or 0
rs = risk["score"] or 0
if es >= 60 and rs <= 40:
    tone = "good"
elif es >= 40 and rs <= 60:
    tone = "warn"
else:
    tone = "bad"

flagged = detect_anomalies(sub_all)
rules = {r["id"]: r["desc"] for r in CFG.get("anomalies", [])}
hits = []
for _, r in flagged.iterrows():
    for aid, desc in rules.items():
        if aid in flagged.columns and r.get(aid) == True:
            hits.append((r["period"], desc))

verdict(
    f"**{entity}** 本期财务健康 **{total:.0f}/100（{g}）**，盈利质量 **{eq['score']:.0f}**、"
    f"财务风险 **{rs:.0f}（{risk['level']}）**。{eq['verdict']}。"
    f"成长方面：{growth['verdict']}。"
    + (f" 当前命中 **{len(hits)}** 条风险预警，建议下看预警摘要。" if hits else " 暂未发现明显风险信号。"),
    tone)

# ---------- 核心指标 ----------
dash_row([
    {"label": "营业收入", "value": fmt_money(row.get("revenue")),
     "sub": f"同比 {_yoy('revenue')}", "color": ACCENT},
    {"label": "净利润", "value": fmt_money(row.get("net_income")),
     "sub": f"同比 {_yoy('net_income')}", "color": TEAL},
    {"label": "毛利率", "value": fmt_pct(row.get("gross_margin")),
     "sub": f"同比 {fmt_pct((row.get('gross_margin__yoy_diff')))}", "color": AMBER},
    {"label": "ROE", "value": fmt_pct(row.get("roe")),
     "sub": f"同比 {fmt_pct(row.get('roe__yoy_diff'))}", "color": "#8B5CF6"},
    {"label": "资产负债率", "value": fmt_pct(row.get("debt_ratio")),
     "sub": "越高偿债压力越大", "color": UP},
    {"label": "净现比", "value": fmt_num(row.get("cash_quality")),
     "sub": "经营现金流/净利润", "color": DOWN},
])

st.markdown("")

# ---------- 健康分 + 趋势 ----------
hc, tc = st.columns([1, 3], gap="large")
with hc:
    section(1, "财务健康", "五维度体检")
    with st.container(border=True):
        cbar = ACCENT
        if total is not None and pd.notna(total):
            color = "#30A46C" if total >= 65 else "#F5A524" if total >= 50 else "#E5484D"
            cbar = color
            st.markdown(f'<div style="display:flex;align-items:baseline;gap:12px;padding:4px 0 10px">'
                        f'<span class="dash-score" style="color:{color}">{total:.0f}</span>'
                        f'<span style="color:#8B98A9;font-size:.85rem">/ 100</span></div>',
                        unsafe_allow_html=True)
            st.progress(int(total) / 100)
        for dim in ["盈利能力", "成长能力", "偿债能力", "营运能力", "现金流"]:
            v = sc.get(dim)
            if v is None or pd.isna(v):
                continue
            st.markdown(score_bar(dim, float(v), cbar), unsafe_allow_html=True)
with tc:
    section(2, "盈利能力趋势", "近 8 个报告期 · 毛利率 / 净利率 / ROE")
    recent = sub_all.tail(8)
    fig = go.Figure()
    for key, color, nm in [("gross_margin", ACCENT, "毛利率"),
                           ("net_margin", TEAL, "净利率"),
                           ("roe", "#8B5CF6", "ROE")]:
        fig.add_trace(go.Scatter(x=recent["period"], y=recent[key], name=nm, mode="lines+markers",
                                 line=dict(color=color, width=2.5), marker=dict(size=6)))
    fig.update_layout(yaxis_tickformat=".0%")
    st.plotly_chart(style_plot(fig, 330), use_container_width=True, config={"displayModeBar": False})

# ---------- 内置模型快览 ----------
section(3, "内置模型快览", "纯本地规则与统计计算 · 详见「智能诊断」")
m1, m2, m3 = st.columns(3)
with m1:
    with st.container(border=True):
        st.markdown(f'<div class="dash-label">盈利质量</div><div class="dash-value" style="color:{TEAL}">'
                    f'{eq["score"]:.0f}<span style="font-size:.9rem;color:#8B98A9"> /100</span></div>',
                    unsafe_allow_html=True)
        st.caption(eq["verdict"])
with m2:
    with st.container(border=True):
        rc = UP if rs > 50 else DOWN if rs <= 30 else AMBER
        st.markdown(f'<div class="dash-label">财务风险</div><div class="dash-value" style="color:{rc}">'
                    f'{rs:.0f}<span style="font-size:.9rem;color:#8B98A9"> /100</span></div>',
                    unsafe_allow_html=True)
        st.caption(f"风险等级：{risk['level']}")
with m3:
    with st.container(border=True):
        st.markdown(f'<div class="dash-label">成长质量</div><div class="dash-value" style="color:{ACCENT}">'
                    f'{growth.get("level", "—")}</div>', unsafe_allow_html=True)
        st.caption(growth["verdict"])
st.caption("→ 完整拆解（杜邦归因、趋势外推、盈利质量/风险明细）请前往「智能诊断」页。")

# ---------- 预警摘要 ----------
section(4, "风险预警摘要", "基于规则引擎的自动检测")
if hits:
    for p, desc in hits[-5:][::-1]:
        st.markdown(f'<div class="dash-card" style="padding:10px 16px;margin-bottom:8px;display:flex;'
                    f'align-items:center;gap:12px"><span style="color:{UP};font-weight:600">{p}</span>'
                    f'<span>{desc}</span></div>', unsafe_allow_html=True)
else:
    st.markdown('<span class="badge badge-ok">当前无预警</span>', unsafe_allow_html=True)
