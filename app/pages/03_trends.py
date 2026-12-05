"""趋势分析：自定义区间、多主体叠加、指标对比、同比视图。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import pandas as pd
import streamlit as st
import plotly.graph_objects as go

from theme import brand, style_plot, SECTOR_COLORS, ACCENT, fmt_pct
from storage.db import init_db, read_facts
from pipeline.normalize import load_yaml
from metrics.engine import build_wide, add_yoy, compute

init_db()
CFG = load_yaml("metrics.yaml")
brand()
st.header("趋势分析")

facts = read_facts()
if facts.empty:
    st.info("暂无数据，请先在「数据管理」采集")
    st.stop()

wide = compute(add_yoy(build_wide(facts)))
entities = sorted(wide["entity_id"].unique())
metric_names = list(CFG["metrics"].keys())

c1, c2 = st.columns([2, 1])
with c1:
    selected = st.multiselect("选择主体（可多选叠加）", entities, default=[entities[0]])
with c2:
    picked = st.multiselect("选择指标", metric_names,
                            default=["gross_margin", "net_margin"])

# 区间筛选
all_periods = sorted(wide["period"].unique())
if len(all_periods) > 1:
    lo, hi = st.select_slider("报告期区间", options=all_periods,
                              value=(all_periods[max(0, len(all_periods) - 9)], all_periods[-1]))
else:
    lo = hi = all_periods[0]

sub = wide[(wide["entity_id"].isin(selected)) & (wide["period"] >= lo) & (wide["period"] <= hi)]

if not selected or not picked:
    st.info("请选择主体和指标")
    st.stop()

# 多指标折叠展示
for mi, m in enumerate(picked):
    cfgm = CFG["metrics"][m]
    fig = go.Figure()
    for ei, e in enumerate(selected):
        d = sub[sub["entity_id"] == e].sort_values("period")
        color = SECTOR_COLORS[ei % len(SECTOR_COLORS)]
        fig.add_trace(go.Scatter(x=d["period"], y=d[m], name=e, mode="lines+markers",
                                 line=dict(color=color, width=2.5), marker=dict(size=6),
                                 connectgaps=True))
    if cfgm["format"] == "percent":
        fig.update_layout(yaxis_tickformat=".0%")
    fig.update_layout(title=cfgm["name"])
    st.plotly_chart(style_plot(fig, 340), use_container_width=True, config={"displayModeBar": False})

# 同比视图
st.subheader("同比增长对比")
c1, c2 = st.columns(2)
with c1:
    yoy_metric = st.selectbox("同比指标", [m for m in metric_names if m.endswith("_yoy")], index=0)
with c2:
    view_mode = st.radio("展示方式", ["折线", "柱状"], horizontal=True)
fig = go.Figure()
for ei, e in enumerate(selected):
    d = sub[sub["entity_id"] == e].sort_values("period")
    color = SECTOR_COLORS[ei % len(SECTOR_COLORS)]
    if view_mode == "折线":
        fig.add_trace(go.Scatter(x=d["period"], y=d[yoy_metric], name=e, mode="lines+markers",
                                 line=dict(color=color, width=2)))
    else:
        fig.add_trace(go.Bar(x=d["period"], y=d[yoy_metric], name=e, marker_color=color))
fig.update_layout(yaxis_tickformat=".0%", title=CFG["metrics"][yoy_metric]["name"])
st.plotly_chart(style_plot(fig, 320), use_container_width=True, config={"displayModeBar": False})

# 原始数据快照
with st.expander("查看指标明细表"):
    cols = ["entity_id", "period"] + picked
    st.dataframe(sub[cols].sort_values(["entity_id", "period"]), use_container_width=True)
