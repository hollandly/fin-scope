"""预警中心：全部异常事件、按主体/规则筛选、严重度。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import pandas as pd
import streamlit as st

from theme import brand, badge, kpi_row
from storage.db import init_db, read_facts
from pipeline.normalize import load_yaml
from metrics.engine import build_wide, add_yoy, compute, detect_anomalies

init_db()
CFG = load_yaml("metrics.yaml")
brand()
st.header("预警中心")

facts = read_facts()
if facts.empty:
    st.info("暂无数据")
    st.stop()
wide = compute(add_yoy(build_wide(facts)))

all_alerts = []
for (eid, period), g in wide.groupby(["entity_id", "period"]):
    r = g.iloc[0]
    for rule in CFG.get("anomalies", []):
        aid = rule["id"]
        if aid in wide.columns and r.get(aid) == True:
            all_alerts.append({"主体": eid, "报告期": period, "规则": rule["desc"],
                               "规则ID": aid, "严重度": "高" if aid in ("cash_profit_divergence", "high_leverage") else "中"})

if not all_alerts:
    st.markdown(badge("当前无预警", "ok"), unsafe_allow_html=True)
    st.stop()

df = pd.DataFrame(all_alerts)
kpi_row([
    {"label": "预警总数", "value": str(len(df)), "accent": "#E5484D"},
    {"label": "涉及主体", "value": str(df["主体"].nunique())},
    {"label": "高风险", "value": str((df["严重度"] == "高").sum()), "accent": "#E5484D"},
])

c1, c2 = st.columns(2)
with c1:
    entity_f = st.multiselect("筛选主体", sorted(df["主体"].unique()), default=sorted(df["主体"].unique()))
with c2:
    sev_f = st.multiselect("严重度", ["高", "中"], default=["高", "中"])
fdf = df[df["主体"].isin(entity_f) & df["严重度"].isin(sev_f)].sort_values("报告期", ascending=False)

for _, r in fdf.iterrows():
    kind = "danger" if r["严重度"] == "高" else "warn"
    st.markdown(f"{badge(r['严重度'], kind)}　**{r['主体']}** · {r['报告期']}　{r['规则']}",
                unsafe_allow_html=True)

with st.expander("导出预警明细"):
    st.download_button("下载 CSV", fdf.to_csv(index=False).encode("utf-8-sig"), file_name="alerts.csv")
