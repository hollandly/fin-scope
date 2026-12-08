"""数据管理：单只/批量抓取、导入、数据质量校验、科目映射维护、数据源状态。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import pandas as pd
import streamlit as st

from theme import brand, badge, kpi_row, panel, panel_end, mobile_hint, responsive_table
from storage.db import (init_db, connect, upsert_facts, upsert_entities, read_facts)
from collectors import a_share, hk_share, internal
from pipeline.normalize import ACCOUNTS

init_db()
brand()
mobile_hint()
st.header("数据管理")

# 数据源状态
conn = connect()
n_facts = conn.execute("SELECT COUNT(*) FROM financial_facts").fetchone()[0]
n_entity = conn.execute("SELECT COUNT(DISTINCT entity_id) FROM financial_facts").fetchone()[0]
n_period = conn.execute("SELECT COUNT(DISTINCT period) FROM financial_facts").fetchone()[0]
by_src = dict(conn.execute("SELECT source,COUNT(*) FROM financial_facts GROUP BY source").fetchall())
conn.close()
kpi_row([
    {"label": "事实总数", "value": f"{n_facts:,}"},
    {"label": "主体数", "value": str(n_entity)},
    {"label": "报告期数", "value": str(n_period)},
    {"label": "A股 / 港股 / 自有", "value": f"{by_src.get('a_share',0)} / {by_src.get('hk_share',0)} / {by_src.get('internal',0)}"},
])

tab1, tab2, tab3, tab4 = st.tabs(["采集数据", "导入自有财务", "数据质量", "科目映射"])

# ---- 采集 ----
with tab1:
    panel("A 股采集", "支持单只或批量（逗号分隔）。数据来自 AkShare 新浪财报。")
    col1, col2 = st.columns([3, 1])
    codes = col1.text_input("股票代码", value="600519", help="多个代码用逗号分隔，如 600519,000858")
    if col2.button("抓取并入库", type="primary", use_container_width=True):
        code_list = [c.strip() for c in codes.split(",") if c.strip()]
        total = 0
        prog = st.progress(0)
        for i, code in enumerate(code_list):
            with st.spinner(f"抓取 {code} ..."):
                try:
                    f = a_share.fetch(code)
                    if f.empty:
                        st.warning(f"{code}: 未抓到数据")
                    else:
                        upsert_facts(f)
                        upsert_entities([a_share.fetch_entity(code)])
                        total += len(f)
                        st.success(f"{code}: 入库 {len(f)} 条")
                except Exception as e:
                    st.error(f"{code}: {e}")
            prog.progress((i + 1) / len(code_list))
        st.cache_data.clear()
        st.info(f"合计入库 {total} 条")

    st.divider()
    panel("港股采集", "港股以年报/中报为主，自动按配置汇率折算为人民币。")
    c1, c2 = st.columns([3, 1])
    hk = c1.text_input("港股代码", value="00700", help="5 位代码，如 00700")
    if c2.button("抓取港股", use_container_width=True):
        with st.spinner("抓取中..."):
            try:
                f = hk_share.fetch(hk.strip())
                if f.empty:
                    st.warning("未抓到数据，接口可能变动，详见控制台")
                else:
                    upsert_facts(f)
                    upsert_entities([hk_share.fetch_entity(hk.strip())])
                    st.success(f"入库 {len(f)} 条")
                    st.cache_data.clear()
            except Exception as e:
                st.error(f"失败: {e}")
    panel_end()

# ---- 导入 ----
with tab2:
    panel("自有财务导入", "模板格式：第一列为科目名，其余列为 YYYY-MM-DD 报告期。科目名需在「科目映射」中对齐。")
    uploaded = st.file_uploader("选择 Excel / CSV", type=["xlsx", "xls", "csv"])
    if uploaded:
        tmp = Path("data/raw") / uploaded.name
        tmp.write_bytes(uploaded.getvalue())
        try:
            f = internal.fetch(str(tmp))
            responsive_table(f.head(10), title_col="account" if "account" in f.columns else None,
                             key="import_preview")
            if st.button("确认导入", type="primary"):
                upsert_facts(f)
                upsert_entities([{"entity_id": "SELF", "name": "自有公司", "source": "internal",
                                  "currency": "CNY", "industry": None}])
                st.success(f"导入 {len(f)} 条")
                st.cache_data.clear()
        except Exception as e:
            st.error(f"解析失败: {e}")
    tmpl = internal.template()
    st.download_button("下载空白模板 (CSV)", tmpl.to_csv(index=False).encode("utf-8-sig"),
                       file_name="finance_template.csv")
    panel_end()

# ---- 数据质量 ----
with tab3:
    panel("数据质量校验", "检查关键科目缺失、异常值、报告期覆盖。")
    facts = read_facts()
    if facts.empty:
        st.info("暂无数据")
    else:
        standard = set(ACCOUNTS["standard_accounts"].keys())
        rows = []
        for eid, g in facts.groupby("entity_id"):
            present = set(g["account"].unique())
            missing = sorted(standard - present)
            periods = sorted(g["period"].unique())
            rows.append({"主体": eid, "报告期数": len(periods), "最新报告期": periods[-1] if periods else "—",
                         "科目覆盖": f"{len(present)}/{len(standard)}", "缺失科目": "、".join(missing[:6]) + ("…" if len(missing) > 6 else "")})
        responsive_table(pd.DataFrame(rows), title_col="主体", key="dq_quality")

        st.subheader("异常数值检测")
        bad = facts[(facts["value"].abs() > 1e14) | (facts["value"].isna())]
        if bad.empty:
            st.markdown(badge("未发现异常数值", "ok"), unsafe_allow_html=True)
        else:
            responsive_table(bad.head(20), title_col="account", key="dq_bad")
    panel_end()

# ---- 科目映射 ----
with tab4:
    panel("科目映射维护", "查看各数据源科目到标准科目的映射；在 config/accounts.yaml 中修改。")
    for src in ["a_share", "hk_share", "internal"]:
        with st.expander(f"{src} （{len(ACCOUNTS.get(src, {}) or {})} 条映射）"):
            m = ACCOUNTS.get(src, {}) or {}
            if m:
                responsive_table(pd.DataFrame([{"原始科目": k, "标准科目": v} for k, v in m.items()]),
                                 title_col="原始科目", key=f"map_{src}")
            else:
                st.caption("暂无映射，请在 config/accounts.yaml 的 internal 段补充")
    st.subheader("标准科目清单")
    responsive_table(pd.DataFrame([{"标准科目": k, "名称": v} for k, v in ACCOUNTS["standard_accounts"].items()]),
                     title_col="标准科目", key="map_standard")
    panel_end()
