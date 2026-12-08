"""智能诊断：系统内置分析模型，不依赖外部 AI。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np
import streamlit as st
import plotly.graph_objects as go

from theme import (brand, inject_css_v2, dash_row, section, verdict, score_bar,
                   style_plot, ACCENT, TEAL, AMBER, UP, DOWN, MUTED, fmt_pct, fmt_num)
from storage.db import init_db, read_facts, read_profile
from metrics.engine import build_wide, add_yoy, compute
from metrics.model import diagnose, trend_forecast
from metrics.investment_verdict import assess

init_db()
inject_css_v2()
brand()
st.header("智能诊断")
st.caption("系统内置分析模型 · 纯本地计算 · 无需外部 AI")

facts = read_facts()
if facts.empty:
    st.info("暂无数据，请先在「数据管理」采集")
    st.stop()

wide = compute(add_yoy(build_wide(facts)))
c1, c2 = st.columns([2, 1])
with c1:
    entity = st.selectbox("选择主体", sorted(wide["entity_id"].unique()), key="diag_entity")
with c2:
    sub = wide[wide["entity_id"] == entity].sort_values("period")
    period = st.selectbox("报告期", list(reversed(sub["period"].tolist())), key="diag_period")

row = sub[sub["period"] == period].iloc[0]
annual = sub[sub["period"].str.endswith("12-31")]
profile = read_profile(entity) or {}
d = diagnose(entity, period, row, annual)
invest = assess(row, sub, market=profile.get("market"), profile=profile)

eq, risk, dup, growth = d["earnings_quality"], d["risk"], d["dupont"], d["growth"]

# 顶部四宫格
dash_row([
    {"label": "盈利质量", "value": f"{eq['score']:.0f}" if eq['score'] else "—",
     "sub": "0-100 越高越好", "color": TEAL},
    {"label": "财务风险", "value": f"{risk['score']:.0f}" if risk['score'] else "—",
     "sub": risk['level'], "color": UP if (risk['score'] or 0) > 50 else DOWN},
    {"label": "成长质量", "value": growth.get("level", "—"), "sub": "营收 vs 利润匹配度", "color": ACCENT},
    {"label": "投资结论", "value": invest["short"] if invest["listed"] else "自有财务",
     "sub": f"财报质地 {invest['score']:.0f}/100" if invest["listed"] and invest.get("score") is not None else "不适用",
     "color": TEAL if invest["tone"] == "good" else AMBER if invest["tone"] == "info" else UP},
])

# 1. 核心结论
section(1, "核心结论", "模型综合判断")
score = eq["score"] or 0
rs = risk["score"] or 0
if score >= 60 and rs <= 40:
    tone = "good"
elif score >= 40 and rs <= 60:
    tone = "warn"
else:
    tone = "bad"
verdict(f"**{entity}** 在 {period} 的盈利质量得分 **{score:.0f}/100**，财务风险 **{rs:.0f}/100**（{risk['level']}）。"
        f"{eq['verdict']}。成长方面：{growth['verdict']}。", tone)

# 2. 盈利质量拆解
section(2, "盈利质量模型", "毛利空间 × 现金含量 × 费用效率")
if eq["parts"]:
    st.markdown("".join(score_bar(name, s, ACCENT if s >= 60 else AMBER) for name, s, _ in eq["parts"]),
                unsafe_allow_html=True)
    st.markdown("")
    for name, s, desc in eq["parts"]:
        st.markdown(f"- **{name}**（{s:.0f}分）：{desc}")
else:
    st.info("盈利质量数据不足")

# 3. 风险评分
section(3, "财务风险模型", "负债 × 流动性 × 现金 × 利息")
if risk["parts"]:
    st.markdown("".join(score_bar(name, s, UP if s > 50 else TEAL) for name, s, _ in risk["parts"]),
                unsafe_allow_html=True)
    st.markdown("")
    for name, s, desc in risk["parts"]:
        st.markdown(f"- **{name}**（{s:.0f}分，越高越危险）：{desc}")
    verdict(f"综合风险等级：**{risk['level']}**。", "warn" if rs > 40 else "good")

# 4. 杜邦归因
section(4, "ROE 变动归因", "连环替代法拆解三因子")
if dup["ok"]:
    verdict(dup["explanation"], "info")
    fig = go.Figure(go.Bar(
        x=[c[0] for c in dup["contributions"]],
        y=[c[1]*100 for c in dup["contributions"]],
        marker_color=[UP if c[1] < 0 else DOWN for c in dup["contributions"]],
        text=[f"{c[1]*100:+.1f}pp" for c in dup["contributions"]], textposition="outside"))
    fig.update_layout(title="各因子对 ROE 变动的贡献（百分点）")
    st.plotly_chart(style_plot(fig, 320), use_container_width=True, config={"displayModeBar": False})
    st.caption("红色=拉低 ROE，绿色=推高 ROE（中国习惯）")
else:
    st.info(dup.get("reason", "归因数据不足"))

# 5. 趋势预测
section(5, "趋势外推预测", "基于近 6 年年报的线性趋势，仅供研究参考")
for key, title, fmt in [("forecast_revenue", "营业收入", "money"), ("forecast_roe", "ROE", "pct")]:
    f = d[key]
    if not f["ok"]:
        st.caption(f"{title}：{f['reason']}")
        continue
    st.markdown(f"**{title}**：近 {len(f['history'])} 年呈 **{f['direction']}** 趋势，"
                f"拟合优度 R² = **{f['r2']:.2f}**"
                + ("（趋势可靠）" if f["reliable"] else "（波动较大，预测需谨慎）"))
    fig = go.Figure()
    hist_x = [str(h["year"]) for h in f["history"]]
    hist_y = [h["value"]/1e8 if fmt == "money" else h["value"]*100 for h in f["history"]]
    fig.add_trace(go.Scatter(x=hist_x, y=hist_y, name="历史", mode="lines+markers",
                             line=dict(color=ACCENT, width=2.5)))
    pred_x = [str(p["year"]) for p in f["forecast"]]
    pred_y = [p["value"]/1e8 if fmt == "money" else p["value"]*100 for p in f["forecast"]]
    fig.add_trace(go.Scatter(x=pred_x, y=pred_y, name="预测", mode="lines+markers",
                             line=dict(color=AMBER, width=2, dash="dash")))
    fig.update_layout(title=f"{title}趋势与预测" + ("（亿元）" if fmt == "money" else "（%）"))
    st.plotly_chart(style_plot(fig, 300), use_container_width=True, config={"displayModeBar": False})

# 6. 成长质量
section(6, "成长质量", "收入与利润的匹配度")
if growth["ok"]:
    st.markdown(f"- 营收同比：**{fmt_pct(growth['revenue_growth'])}**")
    st.markdown(f"- 利润同比：**{fmt_pct(growth['profit_growth'])}**")
    st.markdown(f"- 利润增速 − 营收增速：**{fmt_pct(growth['gap'])}**")
    if growth["receivable_warning"]:
        st.warning("应收账款增速远超营收，增长质量存疑。")
    verdict(growth["verdict"], "warn" if growth["level"] in ("警惕", "危险") else "good")

# 7. 投资结论
section(7, "投资结论", "值不值得投资 · 投资时要注意什么")
if invest["listed"]:
    verdict(f"**明确结论：{invest['short']}**——{invest['headline']} {invest['price_note']}",
            invest["tone"])
    st.markdown("**支持这个结论的地方：**")
    for x in invest["positives"]:
        st.markdown(f"- {x}")
    if invest["negatives"]:
        st.markdown("**拖后腿的地方：**")
        for x in invest["negatives"]:
            st.markdown(f"- {x}")
    st.markdown("**真要投资，先盯住这几样：**")
    for x in invest["cautions"]:
        st.markdown(f"- {x}")
else:
    st.info("当前主体为自有财务，不做上市投资结论；上述模型给出的是经营诊断。")

st.caption("免责声明：以上模型基于历史财报数据的统计与规则计算，仅供学习研究，不构成投资建议。")
