"""深度解读报告：整合所有分析能力，生成一篇连贯、通俗的完整长文。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import streamlit as st
import plotly.graph_objects as go

from theme import (inject_css_v2, hero, dash_row, section, verdict, style_plot,
                   brand, ACCENT, TEAL, AMBER, UP, DOWN, MUTED)
from storage.db import init_db, read_facts, read_profile
from metrics.engine import build_wide, add_yoy, compute
from metrics.percentile import peer_snapshot
from ai.deep_report import build_deep_report
from ai.export_report import to_docx, to_html

init_db()
inject_css_v2()
brand()
st.header("深度解读报告")
st.caption("把公司画像、赚钱能力、成长、现金、家底、竞争力、同行与风险串成一篇完整长文 · 纯本地规则生成")

facts = read_facts()
if facts.empty:
    st.info("数据库为空，请先在「数据管理」采集数据。")
    st.stop()

wide = compute(add_yoy(build_wide(facts)))
c1, c2 = st.columns([2, 1])
with c1:
    entity = st.selectbox("选择主体", sorted(wide["entity_id"].unique()), key="dr_entity")
with c2:
    sub = wide[wide["entity_id"] == entity].sort_values("period")
    period = st.selectbox("报告期", list(reversed(sub["period"].tolist())), key="dr_period")

row = sub[sub["period"] == period].iloc[0]
profile = read_profile(entity) or {}

with st.spinner("正在生成深度解读报告…"):
    rep = build_deep_report(entity, period, row, sub, peer_snapshot(),
                            market=profile.get("market"), profile=profile)
    md = rep["markdown"]
    charts = rep["charts"]
    meta = rep["meta"]

hero(f"{entity} · 深度解读", f"{period}　|　{meta['bm']}　|　健康 {meta['grade']} · 财务风险 {meta['risk']}")

# 关键结论四宫格
risk_score = charts.get("_risk_score")
iv = meta.get("invest") or {}
dash_row([
    {"label": "综合健康", "value": f"{meta['total']:.0f}" if meta['total'] is not None and meta['total'] == meta['total'] else "—",
     "sub": f"评级 {meta['grade']}", "color": TEAL if meta['grade'] in ("优秀", "良好") else AMBER},
    {"label": "投资结论", "value": iv.get("short", "—"),
     "sub": f"财报质地 {iv['score']:.0f}/100" if iv.get("score") is not None else "数据不足",
     "color": TEAL if iv.get("tone") == "good" else AMBER if iv.get("tone") == "info" else UP},
    {"label": "财务风险", "value": meta['risk'], "sub": "越低越安全", "color": DOWN if meta['risk'] in ("低风险", "中低风险") else UP},
    {"label": "报告篇幅", "value": f"{len(rep['sections'])} 章", "sub": f"约 {len(md)} 字", "color": "#8B5CF6"},
])
st.markdown("")

# 阅读模式
mode = st.radio("阅读方式", ["📖 分章精读（含图表）", "📄 全文一览", "⬇️ 导出报告"],
                horizontal=True, key="dr_mode", label_visibility="collapsed")
st.markdown("")

def render_chart(name):
    """在对应章节渲染图表。"""
    if name == "profit_funnel":
        data = charts.get("profit_funnel", [])
        data = [d for d in data if d["value"] >= 0]
        if not data:
            return
        fig = go.Figure(go.Bar(
            x=[d["name"] for d in data],
            y=[d["value"]/1e8 for d in data],
            marker_color=ACCENT,
            text=[f"{d['value']/1e8:.1f}亿" for d in data], textposition="outside"))
        fig.update_layout(title="利润漏斗：从营收到净利润（亿元）")
        st.plotly_chart(style_plot(fig, 300), use_container_width=True, config={"displayModeBar": False})
    elif name == "competitiveness":
        data = charts.get("competitiveness", [])
        if not data:
            return
        fig = go.Figure(go.Bar(
            x=[p["name"] for p in data], y=[p["score"] for p in data],
            marker_color=[TEAL if p["score"] >= 60 else AMBER if p["score"] >= 35 else UP for p in data],
            text=[f"{p['score']:.0f}" for p in data], textposition="outside"))
        fig.update_layout(title="竞争力雷达（各维度得分）", yaxis=dict(range=[0, 100]))
        st.plotly_chart(style_plot(fig, 300), use_container_width=True, config={"displayModeBar": False})
    elif name == "dupont":
        data = charts.get("dupont", [])
        if not data:
            return
        fig = go.Figure(go.Bar(
            x=[c[0] for c in data], y=[c[1]*100 for c in data],
            marker_color=[UP if c[1] < 0 else DOWN for c in data],
            text=[f"{c[1]*100:+.2f}pp" for c in data], textposition="outside"))
        fig.update_layout(title="ROE 变动的三大来源（百分点）")
        st.plotly_chart(style_plot(fig, 300), use_container_width=True, config={"displayModeBar": False})
    elif name == "seasonality":
        data = [q for q in charts.get("seasonality", []) if q["revenue_share"] is not None]
        if not data:
            return
        fig = go.Figure()
        fig.add_trace(go.Bar(x=[q["name"] for q in data], y=[q["revenue_share"]*100 for q in data],
                             name="营收占比", marker_color=ACCENT))
        fig.add_trace(go.Bar(x=[q["name"] for q in data], y=[q["profit_share"]*100 for q in data if q["profit_share"] is not None],
                             name="利润占比", marker_color=AMBER))
        fig.update_layout(title="各季度营收与利润占比（%）", barmode="group")
        st.plotly_chart(style_plot(fig, 300), use_container_width=True, config={"displayModeBar": False})
    elif name == "cash_flow":
        cf = charts.get("cash_flow", {})
        series = cf.get("cfo_series", []) if isinstance(cf, dict) else []
        if len(series) >= 2:
            fig = go.Figure()
            fig.add_trace(go.Bar(x=[y for y, _ in series],
                                 y=[v/1e8 for _, v in series], name="经营现金流",
                                 marker_color=[UP if v < 0 else ACCENT for _, v in series]))
            fig.update_layout(title="近 6 年经营现金流（亿元）")
            st.plotly_chart(style_plot(fig, 280), use_container_width=True, config={"displayModeBar": False})
    elif name == "advice":
        counts = charts.get("advice_counts", {})
        if counts and sum(counts.values()) > 0:
            fig = go.Figure(go.Bar(
                x=[f"P0 立即处理", "P1 重点关注", "P2 长期优化"],
                y=[counts.get("P0", 0), counts.get("P1", 0), counts.get("P2", 0)],
                marker_color=[UP, AMBER, ACCENT],
                text=[counts.get("P0", 0), counts.get("P1", 0), counts.get("P2", 0)],
                textposition="outside"))
            fig.update_layout(title="行动建议分布（按优先级）")
            st.plotly_chart(style_plot(fig, 260), use_container_width=True, config={"displayModeBar": False})
    elif name == "peer":
        import pandas as pd
        peer = charts.get("peer")
        if peer is None or (isinstance(peer, pd.DataFrame) and peer.empty):
            return
        top = peer.sort_values("百分位", ascending=False).head(8)
        fig = go.Figure(go.Bar(
            x=top["百分位"].tolist()[::-1], y=top["指标"].tolist()[::-1],
            orientation="h", marker_color=ACCENT,
            text=[f"{v:.0f}%" for v in top["百分位"].tolist()[::-1]], textposition="outside"))
        fig.update_layout(title="在同行中的百分位（越高越领先）", xaxis=dict(range=[0, 100]))
        st.plotly_chart(style_plot(fig, 320), use_container_width=True, config={"displayModeBar": False})


# 分章内容映射（Markdown 正文来自报告，图表插到对应章节）
CHAPTERS = [
    ("一、先看结论", None),
    ("二、生意模式", None),
    ("三、赚钱能力", "profit_funnel"),
    ("四、成长成色", None),
    ("五、现金含金量", None),
    ("六、家底安全", None),
    ("七、运营效率", "dupont"),
    ("八、竞争力", "competitiveness"),
    ("九、同行定位", "peer"),
    ("十、财报信号", "seasonality"),
    ("十一、未来看点", None),
    ("十二、现金流", "cash_flow"),
    ("十三、资产质量", None),
    ("十四、盈利成色", None),
    ("十五、长期复利", None),
    ("十六、行动建议", "advice"),
    ("十七、小白总结", None),
    ("十八、投资结论", None),
]

# 按 ## 标题切分报告正文，按出现顺序与章节一一对应
import re
parts = re.split(r"\n(?=## )", md)
chapter_bodies = [p for p in parts if p.startswith("## ")]
cover_md = "\n".join(p for p in parts if not p.startswith("## "))

if mode.startswith("📖"):
    tabs = st.tabs([c[0] for c in CHAPTERS])
    for idx, (tab, (label, chart_name)) in enumerate(zip(tabs, CHAPTERS)):
        with tab:
            if chart_name:
                render_chart(chart_name)
            body = chapter_bodies[idx] if idx < len(chapter_bodies) else ""
            # 去掉重复的 ## 标题行，用 section 样式代替
            body = re.sub(r"^## .+\n", "", body)
            st.markdown(body)

elif mode.startswith("📄"):
    # 封面 + 全文
    st.markdown(cover_md)
    for p in parts:
        if p.startswith("## "):
            st.markdown(p)

else:
    section(1, "导出报告", "保存后在 Word / 浏览器中打开；HTML 可用浏览器「打印 → 存为 PDF」")
    st.markdown("报告完整包含 12 个章节，所有数字来自数据库计算。选择需要的格式：\n")
    ec1, ec2, ec3 = st.columns(3)
    with ec1:
        st.download_button("⬇️ Word 文档 (.docx)", data=to_docx(md, f"{entity}_{period}_深度解读"),
                           file_name=f"{entity}_{period}_深度解读.docx",
                           mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                           use_container_width=True)
        st.caption("可用 Word / WPS 直接编辑")
    with ec2:
        st.download_button("⬇️ Markdown (.md)", data=md.encode("utf-8"),
                           file_name=f"{entity}_{period}_深度解读.md",
                           mime="text/markdown", use_container_width=True)
        st.caption("纯文本，便于版本管理")
    with ec3:
        st.download_button("⬇️ 打印版 (.html)", data=to_html(md, f"{entity}_{period}_深度解读").encode("utf-8"),
                           file_name=f"{entity}_{period}_深度解读.html",
                           mime="text/html", use_container_width=True)
        st.caption("浏览器打开 → 打印 → 存为 PDF")
    st.markdown("")
    with st.expander("预览完整 Markdown 源码"):
        st.code(md, language="markdown")

st.caption("免责声明：本报告由规则引擎基于历史财报数据生成，仅供学习研究，不构成投资建议。")
