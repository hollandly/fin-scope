"""财务分析：经典财务指标体系的系统体检——五力雷达/指标全景/共同比/趋势/杜邦五因素/经营建议。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import streamlit as st
import plotly.graph_objects as go

from theme import (inject_css_v2, brand, dash_row, section, verdict, style_plot, responsive_table,
                   ACCENT, TEAL, AMBER, UP, DOWN, MUTED)
from storage.db import init_db, read_facts, read_profile
from metrics.engine import build_wide, add_yoy, compute
from metrics.financial_review import review
from metrics.business_advice import build_business_advice
from metrics.investment_verdict import assess

init_db()
inject_css_v2()
brand()
st.header("财务分析")
st.caption("经典财务指标体系 · 五力评分 / 全景指标 / 结构分析 / 趋势 / 杜邦分解 / 经营建议")

facts = read_facts()
if facts.empty:
    st.info("数据库为空，请先在「数据管理」采集数据。")
    st.stop()

wide = compute(add_yoy(build_wide(facts)))
c1, c2 = st.columns([2, 1])
with c1:
    entity = st.selectbox("选择主体", sorted(wide["entity_id"].unique()), key="fr_entity")
with c2:
    sub = wide[wide["entity_id"] == entity].sort_values("period")
    period = st.selectbox("报告期", list(reversed(sub["period"].tolist())), key="fr_period")

row = sub[sub["period"] == period].iloc[0]
profile = read_profile(entity) or {}
invest = assess(row, sub, market=profile.get("market"), profile=profile)

with st.spinner("正在进行财务指标综合分析…"):
    r = review(entity, period, row, sub)
    ba = build_business_advice(row, r)

scores = r["scores"]
comp = scores.get("综合")

# ===== 顶部：综合评分 + 五力 =====
dash_row([
    {"label": "综合评分", "value": f"{comp:.0f}" if comp is not None else "—",
     "sub": "五能力加权平均", "color": TEAL if (comp or 0) >= 70 else AMBER if (comp or 0) >= 50 else UP},
    {"label": "覆盖指标", "value": f"{len(r['panorama'])} 项", "sub": "五大能力维度", "color": ACCENT},
    {"label": "经营建议", "value": f"{ba['total']} 条", "sub": "五个改进方向", "color": "#8B5CF6"},
    {"label": "投资结论", "value": invest["short"] if invest["listed"] else "自有财务",
     "sub": f"财报质地 {invest['score']:.0f}/100" if invest["listed"] and invest.get("score") is not None else "不适用",
     "color": TEAL if invest["tone"] == "good" else AMBER if invest["tone"] == "info" else UP},
])
st.markdown("")

# ===== 1. 五力雷达 =====
section(1, "五力能力雷达", "盈利 / 成长 / 偿债 / 营运 / 现金流，满分 100")
rc, tc = st.columns([1, 1])
with rc:
    dims = ["盈利能力", "成长能力", "偿债能力", "营运能力", "现金流"]
    vals = [scores.get(d) or 0 for d in dims]
    fig = go.Figure(go.Scatterpolar(
        r=vals + [vals[0]], theta=dims + [dims[0]],
        fill="toself", line=dict(color=ACCENT, width=2),
        fillcolor="rgba(79,142,247,.25)"))
    fig.update_layout(polar=dict(bgcolor="rgba(0,0,0,0)",
                                 radialaxis=dict(visible=True, range=[0, 100], gridcolor="#242B38"),
                                 angularaxis=dict(gridcolor="#242B38")))
    st.plotly_chart(style_plot(fig, 380), use_container_width=True, config={"displayModeBar": False})
with tc:
    for d in dims:
        v = scores.get(d)
        color = TEAL if (v or 0) >= 70 else AMBER if (v or 0) >= 50 else UP
        shown = f"{v:.0f}" if v is not None else "—"
        st.markdown(f'<div style="display:flex;justify-content:space-between;font-size:.9rem;margin:10px 0 4px">'
                    f'<span>{d}</span><strong style="color:{color}">{shown}</strong></div>',
                    unsafe_allow_html=True)
        st.progress(int(v) / 100 if v else 0)

verdict(ba["headline"], "good" if (comp or 0) >= 70 else "warn" if (comp or 0) >= 50 else "bad")

# ===== 2. 指标全景表 =====
section(2, "指标全景", "五大类指标 · 数值 / 评级 / 同比变化（可展开筛选）")
pano = r["panorama"]
if not pano.empty:
    for ability in ["盈利能力", "成长能力", "偿债能力", "营运能力", "现金流"]:
        sub_df = pano[pano["能力维度"] == ability]
        if sub_df.empty:
            continue
        with st.expander(f"**{ability}** — {len(sub_df)} 项指标", expanded=(ability == "盈利能力")):
            show = sub_df[["指标", "本期值", "评级", "同比变化", "方向"]].copy()
            def color_grade(g):
                m = {"优秀": "🟢", "良好": "🔵", "一般": "🟡", "偏弱": "🔴", "数据不足": "⚪"}
                return f"{m.get(g, '')} {g}"
            show["评级"] = show["评级"].map(color_grade)
            responsive_table(show, title_col="指标", key=f"pano_{ability}")

# ===== 3. 共同比结构 =====
section(3, "共同比结构分析", "看每 100 元收入/资产是怎么分布和花掉的")
cs = r["common_size"]
c1, c2 = st.columns(2)
with c1:
    st.markdown("**利润表结构（占营收）**")
    import pandas as pd
    df = pd.DataFrame(cs["income"])
    responsive_table(df, key="cs_income")
with c2:
    st.markdown("**资产负债表结构（占总资产）**")
    df2 = pd.DataFrame(cs["balance"])
    responsive_table(df2, key="cs_balance")

# ===== 4. 水平趋势 =====
section(4, "水平趋势分析", "近 8 年年报定基指数（首年 = 100），看长期成长轨迹")
trend = r["trend"]
if not trend.empty:
    responsive_table(trend, key="h_trend")
    st.caption("指数逐年走高说明持续成长；营收与净利指数对比可看增长质量（净利涨得更快为佳）。")
else:
    st.info("年报数据不足，无法做趋势分析。")

# ===== 5. 杜邦五因素 =====
section(5, "杜邦五因素分解", "ROE = 税负比率 × 利息负担 × 净利率 × 资产周转率 × 权益乘数")
dup = r["dupont"]
if dup["ok"]:
    fig = go.Figure(go.Bar(
        x=[p[0] for p in dup["parts"]], y=[p[1] * 100 for p in dup["parts"]],
        marker_color=[ACCENT, TEAL, AMBER, "#8B5CF6", UP],
        text=[f"{p[1]:.2f}" for p in dup["parts"]], textposition="outside"))
    fig.update_layout(title=f"ROE 构成因子（乘积 = {dup['roe']*100:.1f}%）")
    st.plotly_chart(style_plot(fig, 320), use_container_width=True, config={"displayModeBar": False})
    st.caption("各因子是相乘关系：任何一项过低都会拉低整体 ROE。提升 ROE 可从提高净利率、加快周转、合理用杠杆入手。")
else:
    st.info(dup.get("reason", "杜邦数据不足"))

# 可持续增长
sg = r["sustainable"]
if sg["ok"]:
    st.markdown(f"**可持续增长率上限：{sg['max_growth']*100:.1f}%**　{sg['note']}")

# ===== 6. 经营建议 =====
section(6, "经营建议", "基于指标短板，五个方向的改进动作")
DIR_ICON = {"提升盈利": "💰", "加快周转": "🔄", "优化负债": "⚖️", "改善现金": "💵", "稳健成长": "🌱"}
DIR_COLOR = {"提升盈利": TEAL, "加快周转": ACCENT, "优化负债": AMBER,
             "改善现金": DOWN, "稳健成长": "#8B5CF6"}
for direction, items in ba["advice"].items():
    if not items:
        continue
    icon = DIR_ICON[direction]
    color = DIR_COLOR[direction]
    st.markdown(f'<div class="story-card" style="border-left:3px solid {color}">'
                f'<div style="font-size:1.05rem;font-weight:650;margin-bottom:10px">{icon} {direction}</div>',
                unsafe_allow_html=True)
    for it in items:
        st.markdown(f"**{it['title']}**　`{it['status']}`")
        st.markdown(f"- 问题：{it['problem']}")
        st.markdown(f"- 动作：" + "；".join(it["actions"]) + "。")
        st.markdown(f"- 预期：{it['effect']}。")
    st.markdown('</div>', unsafe_allow_html=True)
    st.markdown("")

# ===== 7. 投资结论 =====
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
    st.info("当前主体是自有财务，不适用上市投资结论；上方经营建议即为本主体的行动清单。")

st.caption("免责声明：以上分析基于历史财报数据的统计与规则计算，仅供学习研究，不构成投资建议。")
