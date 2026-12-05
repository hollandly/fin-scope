"""总览页：主体选择器 + 核心指标卡 + 健康分 + 趋势缩略 + 预警摘要。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import pandas as pd
import streamlit as st
import plotly.graph_objects as go

from theme import brand, kpi_row, badge, style_plot, fmt_pct, fmt_money, UP, DOWN, ACCENT, TEAL, AMBER, MUTED
from storage.db import init_db, read_facts, connect
from pipeline.normalize import load_yaml
from metrics.engine import build_wide, add_yoy, compute, detect_anomalies
from metrics.health import score_all, grade

init_db()
CFG = load_yaml("metrics.yaml")
brand()

facts = read_facts()
if facts.empty:
    st.info("数据库为空。请到「数据管理」抓取 A 股或导入自有财务数据。")
    st.stop()

wide = compute(add_yoy(build_wide(facts)))

# 主体选择 + 报告期
c1, c2 = st.columns([2, 1])
entities = sorted(wide["entity_id"].unique())
with c1:
    entity = st.selectbox("选择主体", entities, key="ov_entity")
with c2:
    sub_all = wide[wide["entity_id"] == entity].sort_values("period")
    periods = sub_all["period"].tolist()
    period = st.selectbox("报告期", list(reversed(periods)), key="ov_period")

row = sub_all[sub_all["period"] == period].iloc[0]

# 指标卡
def delta_of(key):
    d = row.get(f"{key}__yoy_diff")
    return d

kpi_row([
    {"label": "营业收入", "value": fmt_money(row.get("revenue")),
     "delta": f"同比 {fmt_pct(row.get('revenue_yoy'))}", "dir": "up" if (row.get('revenue_yoy') or 0) >= 0 else "down", "accent": ACCENT},
    {"label": "净利润", "value": fmt_money(row.get("net_income")),
     "delta": f"同比 {fmt_pct(row.get('net_income_yoy'))}", "dir": "up" if (row.get('net_income_yoy') or 0) >= 0 else "down", "accent": TEAL},
    {"label": "毛利率", "value": fmt_pct(row.get("gross_margin")),
     "delta": f"{fmt_pct(delta_of('gross_margin'))} 同比", "dir": "up" if (delta_of('gross_margin') or 0) >= 0 else "down", "accent": AMBER},
    {"label": "ROE", "value": fmt_pct(row.get("roe")), "accent": "#8B5CF6"},
    {"label": "资产负债率", "value": fmt_pct(row.get("debt_ratio")), "accent": "#EC4899"},
    {"label": "净现比", "value": f"{row.get('cash_quality', float('nan')):.2f}" if pd.notna(row.get('cash_quality')) else "—",
     "accent": DOWN},
])

# 健康分 + 趋势
hc, tc = st.columns([1, 3])
with hc:
    st.markdown('<div class="panel-head"><div class="panel-bar"></div><div class="panel-title">财务健康评分</div></div>', unsafe_allow_html=True)
    scored = score_all(sub_all)
    sc = scored[scored["period"] == period].iloc[0]
    total = sc["总分"]
    if total is not None and total == total:
        g, gk = grade(total)
        st.markdown(f'<div class="score-wrap"><div class="score-num" style="color:{"#30A46C" if total>=65 else "#F5A524" if total>=50 else "#E5484D"}">{total:.0f}</div>'
                    f'<div>{badge(g, gk)}<div style="font-size:.72rem;color:#8B98A9;margin-top:6px">满分 100</div></div></div>',
                    unsafe_allow_html=True)
        for dim in ["盈利能力", "成长能力", "偿债能力", "营运能力", "现金流"]:
            v = sc[dim]
            if v is None or v != v:
                continue
            st.markdown(f'<div style="display:flex;justify-content:space-between;font-size:.75rem;margin-top:9px">'
                        f'<span style="color:#8B98A9">{dim}</span><span>{v:.0f}</span></div>', unsafe_allow_html=True)
            st.progress(int(v) / 100)

with tc:
    st.markdown('<div class="panel-head"><div class="panel-bar"></div><div>'
                '<div class="panel-title">盈利能力趋势</div>'
                '<div class="panel-desc">近 8 个报告期 · 毛利率 / 净利率 / ROE</div></div></div>',
                unsafe_allow_html=True)
    recent = sub_all.tail(8)
    fig = go.Figure()
    for key, color, nm in [("gross_margin", ACCENT, "毛利率"), ("net_margin", TEAL, "净利率"), ("roe", AMBER, "ROE")]:
        fig.add_trace(go.Scatter(x=recent["period"], y=recent[key], name=nm, mode="lines+markers",
                                 line=dict(color=color, width=2.5), marker=dict(size=6)))
    fig.update_layout(yaxis_tickformat=".0%")
    st.plotly_chart(style_plot(fig, 320), use_container_width=True, config={"displayModeBar": False})

# 预警摘要
st.markdown('<div class="panel-head"><div class="panel-bar"></div><div>'
            '<div class="panel-title">风险预警摘要</div>'
            '<div class="panel-desc">基于规则引擎的自动检测</div></div></div>', unsafe_allow_html=True)
flagged = detect_anomalies(sub_all)
rules = {r["id"]: r["desc"] for r in CFG.get("anomalies", [])}
hits = []
for _, r in flagged.iterrows():
    for aid, desc in rules.items():
        if aid in flagged.columns and r.get(aid) == True:
            hits.append((r["period"], desc))
if hits:
    for p, d in hits[-5:][::-1]:
        st.markdown(f"{badge(p, 'info')}　{d}", unsafe_allow_html=True)
else:
    st.markdown(badge("当前无预警", "ok"), unsafe_allow_html=True)
