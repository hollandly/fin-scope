"""公司全景：纯规则驱动的深度分析，8 个标签页，不依赖 AI。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd
import streamlit as st
import plotly.graph_objects as go

from theme import brand, kpi_row, style_plot, badge, ACCENT, TEAL, AMBER, UP, DOWN, MUTED, SECTOR_COLORS, fmt_money
from storage.db import init_db, read_facts
from pipeline.normalize import load_yaml
from metrics.engine import build_wide, add_yoy, compute
from metrics.health import score_all
from metrics.insights import (company_profile, strengths_and_risks, margin_causal,
                              trend_judgment, profit_funnel, _v, _pct, _num, _money)

init_db()
CFG = load_yaml("metrics.yaml")
brand()
st.header("公司全景分析")
st.caption("纯规则驱动的深度分析 · 不依赖 AI · 数字全部来自财报原始数据")

facts = read_facts()
if facts.empty:
    st.info("暂无数据，请先在「数据管理」采集")
    st.stop()

wide = compute(add_yoy(build_wide(facts)))
scored = score_all(wide)

c1, c2 = st.columns([2, 1])
with c1:
    entity = st.selectbox("选择主体", sorted(wide["entity_id"].unique()), key="pano_entity")
with c2:
    sub = wide[wide["entity_id"] == entity].sort_values("period")
    period = st.selectbox("报告期", list(reversed(sub["period"].tolist())), key="pano_period")

row = sub[sub["period"] == period].iloc[0]
sc = scored[(scored["entity_id"] == entity) & (scored["period"] == period)].iloc[0].to_dict()
annual = sub[sub["period"].str.endswith("12-31")].copy()

tabs = st.tabs(["公司画像", "利润漏斗", "资产负债", "现金流", "运营效率", "成长轨迹", "趋势与归因", "关键发现"])

# ===== 1. 公司画像 =====
with tabs[0]:
    profile = company_profile(row, sub)
    st.subheader(profile["scale"])
    st.markdown(f"**{entity}** · {period} · 综合健康分 **{sc.get('总分', 0):.0f}/100**")
    st.markdown("### 这家公司的特点")
    if profile["tags"]:
        for tag, desc in profile["tags"]:
            st.markdown(f"{badge(tag, 'info')}　{desc}", unsafe_allow_html=True)
    else:
        st.info("数据不足以生成画像")

    st.markdown("### 五个维度得分")
    dims = ["盈利能力", "成长能力", "偿债能力", "营运能力", "现金流"]
    dim_scores = [sc.get(d) or 0 for d in dims]
    fig = go.Figure(go.Bar(x=dims, y=dim_scores,
                           marker_color=[ACCENT, TEAL, AMBER, "#8B5CF6", DOWN],
                           text=[f"{v:.0f}" for v in dim_scores], textposition="outside"))
    fig.update_layout(yaxis=dict(range=[0, 105]), title="五维能力对比")
    st.plotly_chart(style_plot(fig, 320), use_container_width=True, config={"displayModeBar": False})

    st.markdown("### 一句话结论")
    valid = {d: sc.get(d) for d in dims if sc.get(d) is not None}
    if valid:
        best = max(valid, key=valid.get)
        worst = min(valid, key=valid.get)
        st.markdown(f"最强的是 **{best}**，最需要关注 **{worst}**。")

# ===== 2. 利润漏斗 =====
with tabs[1]:
    st.subheader("赚的钱去哪了：从营收到净利润")
    funnel = profit_funnel(row)
    if funnel:
        # 瀑布图
        labels = [f["name"] for f in funnel]
        vals = [f["value"] for f in funnel]
        colors = [ACCENT if v >= 0 else UP for v in vals]
        fig = go.Figure(go.Bar(x=labels, y=[v/1e8 for v in vals], marker_color=colors,
                               text=[f"{v/1e8:.1f}亿" for v in vals], textposition="outside"))
        fig.update_layout(title="利润形成过程（单位：亿元，红=扣减项）")
        st.plotly_chart(style_plot(fig, 380), use_container_width=True, config={"displayModeBar": False})

        st.markdown("### 每 100 元收入，最后剩多少")
        rev = _v(row, "revenue") or 1
        for f in funnel:
            pct = f["pct_of_revenue"] * 100
            st.markdown(f"- **{f['name']}**：{pct:+.1f} 元　<span style='color:#8B98A9'>{f['note']}</span>",
                        unsafe_allow_html=True)

        # 费用率明细
        st.markdown("### 费用花在哪了")
        expense_data = []
        for k, name in [("selling_expense_ratio", "销售费用率"), ("admin_expense_ratio", "管理费用率"),
                        ("rd_expense_ratio", "研发费用率"), ("finance_expense_ratio", "财务费用率")]:
            v = _v(row, k)
            if v is not None:
                expense_data.append({"项目": name, "占收入": _pct(v)})
        if expense_data:
            st.dataframe(pd.DataFrame(expense_data), use_container_width=True)
    else:
        st.info("数据不足")

# ===== 3. 资产负债 =====
with tabs[2]:
    st.subheader("家底结构：钱都在哪、欠了多少")
    c1, c2 = st.columns(2)
    with c1:
        st.metric("总资产", fmt_money(_v(row, "total_assets")))
        st.metric("总负债", fmt_money(_v(row, "total_liabilities")))
        st.metric("股东权益", fmt_money(_v(row, "total_equity")))
        st.metric("资产负债率", _pct(_v(row, "debt_ratio")))
    with c2:
        labels = ["货币资金", "存货", "应收账款", "其他资产"]
        values = [(_v(row, k) or 0) for k in ["cash", "inventory", "accounts_receivable"]]
        other = max(0, (_v(row, "total_assets") or 0) - sum(values))
        values.append(other)
        fig = go.Figure(go.Pie(labels=labels, values=values, hole=0.5, marker_colors=SECTOR_COLORS[:4]))
        fig.update_layout(title="资产构成")
        st.plotly_chart(style_plot(fig, 320), use_container_width=True, config={"displayModeBar": False})

    st.markdown("### 结构解读")
    for k, label in [("cash_ratio", "现金占总资产"), ("inventory_ratio", "存货占总资产"),
                     ("receivable_ratio", "应收占总资产"), ("equity_ratio", "股东权益占比")]:
        v = _v(row, k)
        if v is not None:
            st.markdown(f"- **{label}**：{_pct(v)}")

    st.markdown("### 偿债能力")
    for k, label in [("current_ratio", "流动比率"), ("debt_ratio", "资产负债率"),
                     ("interest_coverage", "利息保障倍数")]:
        v = _v(row, k)
        if v is not None:
            st.markdown(f"- **{label}**：{_num(v)}")

# ===== 4. 现金流 =====
with tabs[3]:
    st.subheader("赚的是真钱吗")
    c1, c2, c3 = st.columns(3)
    with c1:
        st.metric("经营现金流", fmt_money(_v(row, "operating_cash_flow")))
    with c2:
        st.metric("净利润", fmt_money(_v(row, "net_income")))
    with c3:
        st.metric("净现比", _num(_v(row, "cash_quality")))

    cq = _v(row, "cash_quality")
    if cq is not None:
        if cq >= 1:
            st.success(f"净现比 {_num(cq)}：收回的现金比账面利润还多，赚的是真金白银。")
        elif cq >= 0.5:
            st.warning(f"净现比 {_num(cq)}：现金回收略低于利润，需关注应收账款。")
        else:
            st.error(f"净现比 {_num(cq)}：利润大量是应收账款，钱没真正到手，风险较高。")

    # 现金 vs 利润趋势
    if len(annual) >= 2:
        fig = go.Figure()
        fig.add_trace(go.Bar(x=annual["period"], y=annual["operating_cash_flow"]/1e8,
                             name="经营现金流", marker_color=TEAL))
        fig.add_trace(go.Bar(x=annual["period"], y=annual["net_income"]/1e8,
                             name="净利润", marker_color=ACCENT))
        fig.update_layout(title="经营现金流 vs 净利润（亿元）", barmode="group")
        st.plotly_chart(style_plot(fig, 340), use_container_width=True, config={"displayModeBar": False})

    st.markdown("### 自由现金流")
    fcf = _v(row, "fcf")
    st.markdown(f"- 自由现金流：**{fmt_money(fcf)}**　（经营现金流 − 资本开支）")
    st.markdown(f"- 自由现金流率：**{_pct(_v(row, 'fcf_margin'))}**　（占营收比例）")

# ===== 5. 运营效率 =====
with tabs[4]:
    st.subheader("生意做得细不细")
    c1, c2, c3 = st.columns(3)
    with c1:
        st.metric("存货周转天数", f"{_num(_v(row, 'inventory_days'), 0)} 天")
    with c2:
        st.metric("应收周转天数", f"{_num(_v(row, 'receivable_days'), 0)} 天")
    with c3:
        st.metric("总资产周转率", _num(_v(row, "asset_turnover")))

    st.markdown("### 周转效率解读")
    inv_d = _v(row, "inventory_days")
    if inv_d is not None:
        if inv_d >= 365:
            st.info(f"存货平均 **{inv_d:.0f} 天**周转一次——货压得久。对白酒、奢侈品等需要陈化的行业是正常的；对快消品则是危险信号。")
        elif inv_d <= 60:
            st.success(f"存货 **{inv_d:.0f} 天**就卖完一轮，货很畅销。")
        else:
            st.markdown(f"存货 **{inv_d:.0f} 天**周转一次，属正常水平。")

    rec_d = _v(row, "receivable_days")
    if rec_d is not None:
        st.markdown(f"应收账款平均 **{rec_d:.0f} 天**收回。" + ("收账很快。" if rec_d < 60 else "收账偏慢，注意坏账风险。"))
    else:
        st.markdown("应收账款极小或无数据，周转天数不适用——这通常意味着公司先款后货、议价能力强。")

    # 周转率趋势
    if len(annual) >= 3 and "inventory_turnover" in annual.columns:
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=annual["period"], y=annual["asset_turnover"],
                                 name="总资产周转率", mode="lines+markers", line=dict(color=ACCENT, width=2)))
        fig.update_layout(title="资产使用效率趋势")
        st.plotly_chart(style_plot(fig, 300), use_container_width=True, config={"displayModeBar": False})

# ===== 6. 成长轨迹 =====
with tabs[5]:
    st.subheader("是在长大还是在缩水")
    if len(annual) >= 2:
        c1, c2 = st.columns(2)
        with c1:
            fig = go.Figure()
            fig.add_trace(go.Bar(x=annual["period"], y=annual["revenue"]/1e8,
                                 marker_color=[UP if (r >= 0) else DOWN for r in annual["revenue_yoy"].fillna(0)]))
            fig.update_layout(title="营业收入（亿元）· 红=增长 绿=下滑")
            st.plotly_chart(style_plot(fig, 320), use_container_width=True, config={"displayModeBar": False})
        with c2:
            fig = go.Figure()
            fig.add_trace(go.Bar(x=annual["period"], y=annual["net_income"]/1e8,
                                 marker_color=[UP if (r >= 0) else DOWN for r in annual["net_income_yoy"].fillna(0)]))
            fig.update_layout(title="净利润（亿元）· 红=增长 绿=下滑")
            st.plotly_chart(style_plot(fig, 320), use_container_width=True, config={"displayModeBar": False})

    st.markdown("### 近 10 年成长明细")
    view = annual.tail(10)[["period", "revenue", "net_income", "revenue_yoy", "net_income_yoy"]].copy()
    view["revenue"] = view["revenue"].map(lambda x: f"{x/1e8:.1f}亿" if x == x else "—")
    view["net_income"] = view["net_income"].map(lambda x: f"{x/1e8:.1f}亿" if x == x else "—")
    view["revenue_yoy"] = view["revenue_yoy"].map(_pct)
    view["net_income_yoy"] = view["net_income_yoy"].map(_pct)
    view.columns = ["报告期", "营业收入", "净利润", "营收同比", "净利同比"]
    st.dataframe(view.set_index("报告期"), use_container_width=True)

    # CAGR
    if len(annual) >= 5:
        r0, r1 = annual.iloc[-5], annual.iloc[-1]
        yrs = int(r1["period"][:4]) - int(r0["period"][:4])
        if yrs > 0 and r0["revenue"] > 0:
            rev_cagr = (r1["revenue"]/r0["revenue"])**(1/yrs) - 1
            st.markdown(f"**近 {yrs} 年营收复合增长率（CAGR）：{rev_cagr*100:.1f}%**")
        if yrs > 0 and r0["net_income"] > 0:
            ni_cagr = (r1["net_income"]/r0["net_income"])**(1/yrs) - 1
            st.markdown(f"**近 {yrs} 年净利润复合增长率（CAGR）：{ni_cagr*100:.1f}%**")

# ===== 7. 趋势与归因 =====
with tabs[6]:
    st.subheader("长期趋势")
    for line in trend_judgment(sub):
        st.markdown(line)

    st.markdown("### 本期净利率变动归因")
    for line in margin_causal(row):
        if line.startswith("**"):
            st.markdown(f"**{line.strip('*')}**")
        elif line.startswith("-"):
            st.markdown(line)
        else:
            st.markdown(line)

# ===== 8. 关键发现 =====
with tabs[7]:
    st.subheader("系统自动发现")
    strengths, risks = strengths_and_risks(row)
    c1, c2 = st.columns(2)
    with c1:
        st.markdown(f"### ✅ 亮点（{len(strengths)} 条）")
        for s in strengths:
            st.markdown(f"**{s['title']}**")
            st.markdown(f"{s['detail']}")
            st.markdown("---")
        if not strengths:
            st.info("本期未发现明显亮点")
    with c2:
        st.markdown(f"### ⚠️ 风险（{len(risks)} 条）")
        for r in risks:
            st.markdown(f"**{r['title']}**")
            st.markdown(f"{r['detail']}")
            st.markdown("---")
        if not risks:
            st.info("本期未发现明显风险信号")

    st.markdown("### 后续该盯什么")
    st.markdown("- **毛利率**：连续两季下滑超过 3 个百分点，说明产品竞争力在弱化")
    st.markdown("- **净现比**：跌破 1 要警惕，跌破 0.5 说明利润严重虚高")
    st.markdown("- **应收账款增速**：超过营收增速 20 个百分点，说明在靠赊账冲业绩")
    st.markdown("- **资产负债率**：超过 70% 且继续上升，财务风险显著加大")
    st.markdown("- **存货周转天数**：突然大幅拉长，可能是产品滞销")

    st.download_button("导出全景分析（Markdown）",
                       f"# {entity} 公司全景分析\n\n报告期：{period}\n\n"
                       f"## 画像\n{profile['scale']}\n" +
                       "\n".join(f"- {t}: {d}" for t, d in profile["tags"]) +
                       "\n\n## 亮点\n" + "\n".join(f"- {s['title']}: {s['detail']}" for s in strengths) +
                       "\n\n## 风险\n" + "\n".join(f"- {r['title']}: {r['detail']}" for r in risks) +
                       "\n\n## 趋势\n" + "\n".join(trend_judgment(sub)) +
                       "\n\n## 归因\n" + "\n".join(margin_causal(row)),
                       file_name=f"{entity}_{period}_全景分析.md")
