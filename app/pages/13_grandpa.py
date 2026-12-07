"""说给爷爷听：一个财务术语都不用的大白话解读，大字、口语、能导出。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import streamlit as st

from theme import brand, inject_css
from storage.db import init_db, read_facts
from metrics.engine import build_wide, add_yoy, compute
from ai.grandpa_report import build_grandpa_report
from ai.export_report import to_docx, to_html

init_db()
brand()


def _md_to_html(text: str) -> str:
    """把报告 Markdown 转成适合大字的 HTML（标题/段落/粗体）。"""
    import html as htmllib
    import re

    def inline(t):
        t = htmllib.escape(t)
        t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
        return t

    out = []
    for line in text.split("\n"):
        if not line.strip():
            continue
        if line.startswith("# "):
            out.append(f"<h1>{inline(line[2:])}</h1>")
        elif line.startswith("## "):
            out.append(f"<h2>{inline(line[3:])}</h2>")
        elif line.startswith("---"):
            out.append("<hr>")
        elif re.match(r"^\s*\d+\. ", line):
            out.append(f"<p style='padding-left:1em'>{inline(re.sub(r'^\s*\d+\.\s*', '', line))}</p>")
        elif line.startswith("- "):
            out.append(f"<p style='padding-left:1em'>• {inline(line[2:])}</p>")
        else:
            out.append(f"<p>{inline(line)}</p>")
    return "\n".join(out)


# 大字、宽行距的朗读友好样式
st.markdown("""
<style>
.grandpa-wrap { font-size: 19px !important; line-height: 2.0 !important; }
.grandpa-wrap h1 { font-size: 30px !important; font-weight: 700 !important; }
.grandpa-wrap h2 { font-size: 23px !important; margin-top: 1.5rem !important; color: #F5A524 !important; }
.grandpa-wrap p, .grandpa-wrap li { font-size: 19px !important; line-height: 2.0 !important; }
.grandpa-wrap strong { color: #F5A524 !important; }
.grandpa-note { background: rgba(245,165,36,.1); border-left: 4px solid #F5A524;
                padding: 12px 18px; border-radius: 6px; font-size: 16px; color: #d9c9a8; }
</style>
""", unsafe_allow_html=True)

st.header("说给爷爷听的大白话")
st.markdown('<div class="grandpa-note">一个财务词儿都不用。就像孙子坐在炕头，把这家公司的账，一桩一桩念给爷爷听。字大、话白，听完就能拿主意。</div>',
            unsafe_allow_html=True)
st.markdown("")

facts = read_facts()
if facts.empty:
    st.info("账本还是空的，先去「数据管理」抓点数据来。")
    st.stop()

wide = compute(add_yoy(build_wide(facts)))
c1, c2 = st.columns([2, 1])
with c1:
    entity = st.selectbox("看哪家", sorted(wide["entity_id"].unique()), key="gp_entity")
with c2:
    sub = wide[wide["entity_id"] == entity].sort_values("period")
    period = st.selectbox("哪一期", list(reversed(sub["period"].tolist())), key="gp_period")

row = sub[sub["period"] == period].iloc[0]
rep = build_grandpa_report(entity, period, row, sub)
md = rep["markdown"]

# 字号切换
big = st.toggle("用特大字（念给长辈听）", value=False, key="gp_big")
st.markdown("")

if big:
    st.markdown(f'<div class="grandpa-wrap">{_md_to_html(md)}</div>', unsafe_allow_html=True)
else:
    st.markdown(md)

st.markdown("")
st.divider()
st.subheader("把这份念叨带走")
e1, e2, e3 = st.columns(3)
with e1:
    st.download_button("📄 大字 Word", data=to_docx(md, f"{entity}_{period}_说给爷爷听"),
                       file_name=f"{entity}_{period}_说给爷爷听.docx",
                       mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                       use_container_width=True)
with e2:
    st.download_button("🌐 打印版（存PDF）", data=to_html(md, f"{entity}_{period}_说给爷爷听").encode("utf-8"),
                       file_name=f"{entity}_{period}_说给爷爷听.html",
                       mime="text/html", use_container_width=True)
with e3:
    st.download_button("📝 纯文字", data=md.encode("utf-8"),
                       file_name=f"{entity}_{period}_说给爷爷听.md",
                       mime="text/markdown", use_container_width=True)
st.caption("这解读是照着账本上的数说的，图的明白，不做买卖的主意。")
