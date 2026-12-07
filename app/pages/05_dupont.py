"""杜邦分解：ROE = 净利率 × 总资产周转率 × 权益乘数，趋势 + 因子拆解。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import streamlit as st
import plotly.graph_objects as go

from theme import brand, style_plot, ACCENT, TEAL, AMBER, MUTED, fmt_pct
from storage.db import init_db, read_facts
from metrics.engine import build_wide, add_yoy, compute

init_db()
brand()
st.header("杜邦分解")
st.caption("ROE = 净利率 × 总资产周转率 × 权益乘数 —— 拆解盈利来源")

facts = read_facts()
if facts.empty:
    st.info("暂无数据")
    st.stop()
wide = compute(add_yoy(build_wide(facts)))
e = st.selectbox("选择主体", sorted(wide["entity_id"].unique()))
sub = wide[wide["entity_id"] == e].sort_values("period").tail(10)

need = ["roe", "net_margin", "asset_turnover", "equity_multiplier"]
avail = [c for c in need if c in sub.columns and sub[c].notna().any()]
if "roe" not in avail:
    st.warning("ROE 数据不足，请检查净利润与权益科目")
    st.stop()

fig = go.Figure()
colors = {"roe": ACCENT, "net_margin": TEAL, "asset_turnover": AMBER, "equity_multiplier": MUTED}
names = {"roe": "ROE", "net_margin": "净利率", "asset_turnover": "总资产周转率", "equity_multiplier": "权益乘数"}
for c in avail:
    fig.add_trace(go.Scatter(x=sub["period"], y=sub[c], name=names[c], mode="lines+markers",
                             line=dict(color=colors[c], width=2.5), marker=dict(size=6)))
fig.update_layout(title="ROE 与三大驱动因子")
st.plotly_chart(style_plot(fig, 380), use_container_width=True, config={"displayModeBar": False})

# 因子贡献表
st.subheader("因子明细")
view = sub[["period"] + avail].copy()
for c in avail:
    if c != "equity_multiplier":
        view[c] = view[c].map(lambda v: f"{v*100:.2f}%" if v is not None and v == v else "—")
    else:
        view[c] = view[c].map(lambda v: f"{v:.2f}x" if v is not None and v == v else "—")
st.dataframe(view.set_index("period"), use_container_width=True)

# 归因：ROE 变动由哪个因子主导
st.subheader("ROE 变动归因")
if len(sub) >= 2:
    last, prev = sub.iloc[-1], sub.iloc[-2]
    d_roe = (last["roe"] - prev["roe"]) if "roe" in sub else None
    st.markdown(f"最近一期 ROE 变动：**{fmt_pct(d_roe) if d_roe is not None else '—'}**")
    for c in ["net_margin", "asset_turnover", "equity_multiplier"]:
        if c in sub:
            d = last[c] - prev[c]
            arrow = "↑" if d > 0 else "↓" if d < 0 else "→"
            st.markdown(f"- {names[c]}: {arrow} {fmt_pct(d) if c!='equity_multiplier' else f'{d:.2f}x'}")
