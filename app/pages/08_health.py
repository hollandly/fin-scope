"""健康评分：五维度雷达 + 主体排名 + 评分明细。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import pandas as pd
import streamlit as st
import plotly.graph_objects as go

from theme import brand, style_plot, badge, kpi_row, SECTOR_COLORS
from storage.db import init_db, read_facts
from metrics.engine import build_wide, add_yoy, compute
from metrics.health import score_all, grade

init_db()
brand()
st.header("财务健康评分")
st.caption("盈利 / 成长 / 偿债 / 营运 / 现金流 五维度综合打分（0-100）")

facts = read_facts()
if facts.empty:
    st.info("暂无数据")
    st.stop()
wide = compute(add_yoy(build_wide(facts)))
scored = score_all(wide)
latest = scored.sort_values("period").groupby("entity_id").tail(1)

c1, c2 = st.columns([2, 1])
with c1:
    entity = st.selectbox("选择主体", sorted(latest["entity_id"].unique()))
with c2:
    period = st.selectbox("报告期", list(reversed(scored[scored["entity_id"] == entity]["period"].unique().tolist())))

r = scored[(scored["entity_id"] == entity) & (scored["period"] == period)].iloc[0]
total = r["总分"]
dims = ["盈利能力", "成长能力", "偿债能力", "营运能力", "现金流"]

if total is not None and total == total:
    g, gk = grade(total)
    kpi_row([{"label": "综合得分", "value": f"{total:.0f}", "accent": "#4F8EF7"},
             {"label": "评级", "value": g},
             {"label": "最强维度", "value": max(dims, key=lambda d: r[d] if r[d] == r[d] else 0)},
             {"label": "最弱维度", "value": min(dims, key=lambda d: r[d] if r[d] == r[d] else 100)}])

    col1, col2 = st.columns([1, 1])
    with col1:
        vals = [float(r[d]) if r[d] == r[d] else 0 for d in dims]
        fig = go.Figure(go.Scatterpolar(r=vals + [vals[0]], theta=dims + [dims[0]], fill="toself",
                                        line=dict(color="#4F8EF7", width=2), opacity=0.7))
        fig.update_layout(polar=dict(radialaxis=dict(visible=True, range=[0, 100], gridcolor="#242B38")),
                          title=f"{entity} · 能力雷达")
        st.plotly_chart(style_plot(fig, 420), use_container_width=True, config={"displayModeBar": False})
    with col2:
        st.subheader("维度得分")
        for d in dims:
            v = r[d]
            if v is None or v != v:
                continue
            st.markdown(f"**{d}**　{v:.0f}/100")
            st.progress(int(v) / 100)
        st.caption("评分基于阈值区间映射，仅作相对参考，不构成投资建议。")
else:
    st.info("该报告期数据不足以评分")

st.subheader("主体排名（最新报告期）")
rank = latest[["entity_id", "period", "总分"] + dims].dropna(subset=["总分"]).sort_values("总分", ascending=False)
if not rank.empty:
    fig = go.Figure(go.Bar(x=rank["entity_id"], y=rank["总分"],
                           marker_color=[SECTOR_COLORS[i % len(SECTOR_COLORS)] for i in range(len(rank))],
                           text=rank["总分"].round(0), textposition="outside"))
    fig.update_layout(yaxis=dict(range=[0, 105]), title="综合得分排名")
    st.plotly_chart(style_plot(fig, 340), use_container_width=True, config={"displayModeBar": False})
