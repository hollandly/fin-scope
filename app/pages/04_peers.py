"""同行对比：横向柱状、分位数排名、雷达图。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import pandas as pd
import streamlit as st
import plotly.graph_objects as go

from theme import brand, style_plot, SECTOR_COLORS, ACCENT, TEAL, fmt_pct
from storage.db import init_db, read_facts
from pipeline.normalize import load_yaml
from metrics.engine import build_wide, add_yoy, compute

init_db()
CFG = load_yaml("metrics.yaml")
PEERS = load_yaml("peers.yaml")
brand()
st.header("同行对比")

facts = read_facts()
if facts.empty:
    st.info("暂无数据")
    st.stop()
wide = compute(add_yoy(build_wide(facts)))

groups = {k: v for k, v in PEERS["groups"].items() if isinstance(v, list) and v}
if not groups:
    st.info("请在 config/peers.yaml 配置同行分组")
    st.stop()

gname = st.selectbox("选择同行组", list(groups.keys()))
ids = [x for x in groups[gname] if x in set(wide["entity_id"])]
if not ids:
    st.warning("该分组的主体尚未导入数据")
    st.stop()

# 每个主体取最新报告期
latest = wide[wide["entity_id"].isin(ids)].sort_values("period").groupby("entity_id").tail(1)
metric_names = list(CFG["metrics"].keys())

c1, c2 = st.columns([2, 1])
with c1:
    m = st.selectbox("对比指标", metric_names, index=0)
with c2:
    chart_type = st.radio("图表", ["柱状排名", "分位数"], horizontal=True)

cfgm = CFG["metrics"][m]
d = latest[["entity_id", m]].dropna().sort_values(m, ascending=False)

if chart_type == "柱状排名":
    colors = [SECTOR_COLORS[i % len(SECTOR_COLORS)] for i in range(len(d))]
    fig = go.Figure(go.Bar(x=d["entity_id"], y=d[m], marker_color=colors, text=d[m].round(3), textposition="outside"))
    fig.update_layout(title=f"{cfgm['name']} · 最新报告期")
else:
    fig = go.Figure()
    for i, (_, r) in enumerate(d.iterrows()):
        fig.add_trace(go.Scatter(x=[r[m]], y=[r["entity_id"]], mode="markers", name=r["entity_id"],
                                 marker=dict(size=14, color=SECTOR_COLORS[i % len(SECTOR_COLORS)])))
    fig.update_layout(title=f"{cfgm['name']} 分布", xaxis_title=cfgm["name"])
if cfgm["format"] == "percent":
    fig.update_layout(xaxis_tickformat=".0%", yaxis_tickformat=".0%")
st.plotly_chart(style_plot(fig, 360), use_container_width=True, config={"displayModeBar": False})

# 雷达图（多维度）
st.subheader("多维能力雷达")
radar_metrics = ["gross_margin", "net_margin", "roe", "asset_turnover", "current_ratio", "cash_quality"]
radar_metrics = [m for m in radar_metrics if m in latest.columns and latest[m].notna().any()]
if radar_metrics:
    fig = go.Figure()
    for i, e in enumerate(ids):
        r = latest[latest["entity_id"] == e].iloc[0]
        vals = [float(r.get(x)) if pd.notna(r.get(x)) else 0 for x in radar_metrics]
        fig.add_trace(go.Scatterpolar(r=vals, theta=[CFG["metrics"][x]["name"] for x in radar_metrics],
                                      fill="toself", name=e, line=dict(color=SECTOR_COLORS[i % len(SECTOR_COLORS)]),
                                      opacity=0.6))
    fig.update_layout(polar=dict(radialaxis=dict(visible=True, gridcolor="#242B38")),
                      title="能力雷达（归一化前原始值，仅作形状对比）")
    st.plotly_chart(style_plot(fig, 460), use_container_width=True, config={"displayModeBar": False})

# 明细
st.subheader("对比明细")
view_cols = ["entity_id", "period"] + [m for m in radar_metrics if m in latest.columns]
st.dataframe(latest[view_cols].sort_values("entity_id"), use_container_width=True)
