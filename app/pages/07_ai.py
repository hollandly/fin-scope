"""AI 解读：生成、历史缓存、对比解读。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import pandas as pd
import streamlit as st

from theme import brand, badge, panel, panel_end
from storage.db import init_db, connect, read_facts
from pipeline.normalize import load_yaml
from metrics.engine import build_wide, add_yoy, compute, detect_anomalies

init_db()
CFG = load_yaml("metrics.yaml")
brand()
st.header("AI 财报解读")
st.caption("基于结构化指标生成点评。数字来自数据库，AI 仅做解读，不参与计算。")

facts = read_facts()
if facts.empty:
    st.info("暂无数据")
    st.stop()
wide = compute(add_yoy(build_wide(facts)))

c1, c2 = st.columns(2)
with c1:
    entity = st.selectbox("主体", sorted(wide["entity_id"].unique()))
with c2:
    sub = wide[wide["entity_id"] == entity].sort_values("period")
    period = st.selectbox("报告期", list(reversed(sub["period"].tolist())))

row = sub[sub["period"] == period].iloc[0]
metrics = {k: (float(row[k]) if k in row and pd.notna(row[k]) else None) for k in CFG["metrics"].keys()}
flagged = detect_anomalies(sub)
alert_row = flagged[flagged["period"] == period]
anomalies = []
for rule in CFG.get("anomalies", []):
    aid = rule["id"]
    if aid in alert_row.columns and alert_row.iloc[0].get(aid) == True:
        anomalies.append(rule["desc"])

# 后端配置
panel("解读设置", "自有财务数据建议用本地 Ollama，数据不出机器。")
c1, c2 = st.columns([1, 2])
with c1:
    backend = st.radio("后端", ["ollama", "api"], format_func=lambda x: "本地 Ollama" if x == "ollama" else "API 代理")
with c2:
    model = st.text_input("模型名", value="qwen2.5:7b" if backend == "ollama" else "qwen-plus")
texts = st.text_area("补充财报文本（可选，粘贴管理层讨论等段落）", height=90)
panel_end()

# 历史缓存
conn = connect()
history = conn.execute("SELECT model,content FROM ai_reviews WHERE entity_id=? AND period=? ORDER BY created_at DESC",
                       (entity, period)).fetchall()
conn.close()

if st.button("生成解读", type="primary"):
    from ai.analyzer import review
    hist_keys = ["period", "revenue", "net_income", "gross_margin", "net_margin", "roe",
                 "debt_ratio", "cash_quality", "revenue_yoy", "net_income_yoy"]
    history_data = sub.tail(8)[[c for c in hist_keys if c in sub.columns]].to_dict("records")
    with st.spinner("AI 分析中..."):
        try:
            out = review(entity, period, metrics, anomalies, backend=backend, model=model,
                         texts=texts, history=history_data)
            conn = connect()
            conn.execute("INSERT OR REPLACE INTO ai_reviews(entity_id,period,model,content) VALUES(?,?,?,?)",
                         (entity, period, model, out))
            conn.commit()
            conn.close()
            st.markdown("---")
            st.markdown(out)
        except Exception as e:
            st.error(f"生成失败: {e}")
            if backend == "ollama":
                st.caption("提示：请确认本机已安装 Ollama 并运行 `ollama pull qwen2.5:7b`")

if history:
    st.subheader("历史解读")
    for i, (mdl, content) in enumerate(history[:3]):
        with st.expander(f"{mdl} · {content[:40].replace(chr(10),' ')}..."):
            st.markdown(content)
