"""数据管理：单只/批量抓取、导入、数据质量校验、科目映射维护、数据源状态。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import pandas as pd
import streamlit as st

from theme import brand, badge, kpi_row, panel, panel_end, mobile_hint, responsive_table, company_card
from storage.db import (init_db, connect, upsert_facts, upsert_entities, read_facts,
                        upsert_profile, read_profile)
from collectors import a_share, hk_share, internal, company, demo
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
    # 示例数据兜底：云端行情接口常被限流，提供一键体验
    with st.expander("🤖 抓不到数据？先加载示例数据体验完整分析", expanded=False):
        st.caption("内置贵州茅台、腾讯控股的真实财报样例（公开数据）。仅用于演示，不构成投资建议。")
        demo_items = demo.available()
        if demo_items:
            st.markdown("　".join(f"- {d['name']}（{d['entity_id']}）" for d in demo_items))
        if st.button("一键加载示例数据", type="secondary", key="load_demo"):
            df = demo.load_facts()
            if df.empty:
                st.error("示例数据包缺失，请检查 data/sample 目录")
            else:
                upsert_facts(df)
                for key, prof in demo.load_profiles().items():
                    if not prof:
                        continue
                    upsert_profile(prof)
                    upsert_entities([{"entity_id": key, "name": prof.get("name") or key,
                                      "source": prof.get("market", "a_share"),
                                      "currency": "CNY" if prof.get("market") == "a_share" else "HKD",
                                      "industry": prof.get("industry")}])
                st.cache_data.clear()
                st.success(f"已加载 {len(df)} 条示例事实，去「总览」就能看到完整分析。")
                st.rerun()

    st.divider()
    panel("A 股采集", "输入公司中文名或代码均可。数据来自 AkShare 新浪财报。")

    def pick_target(query: str, market: str, key_prefix: str, default: str):
        """输入代码或中文名，返回 (代码, 显示名)。"""
        q = (query or "").strip()
        if not q:
            return default, default
        if "," in q or q.isdigit():
            return q, q
        with st.spinner("正在查找公司…"):
            hits = company.search(q, market, limit=6)
        if hits:
            labels = [f"{h['name']} · {h['code']}" for h in hits]
            picked = st.selectbox("匹配到这些公司，选一个", labels, key=f"{key_prefix}_pick")
            return hits[labels.index(picked)]["code"], picked
        st.caption(f"没找到同名公司，将按代码「{q}」尝试抓取")
        return q, q

    a_query = st.text_input("公司名称或股票代码", value="贵州茅台",
                            help="支持中文名，如「贵州茅台」「宁德时代」；多个代码用逗号分隔",
                            key="a_query")
    a_code, a_label = pick_target(a_query, "a_share", "a", "600519")
    c1, c2 = st.columns([3, 1])
    c1.caption(f"将抓取：**{a_label}**")
    if c2.button("抓取并入库", type="primary", use_container_width=True):
        code_list = [c.strip() for c in a_code.split(",") if c.strip()]
        total = 0
        profiles = []
        prog = st.progress(0)
        for i, code in enumerate(code_list):
            with st.spinner(f"抓取 {code} 财务数据…"):
                try:
                    f = a_share.fetch(code)
                    if f.empty:
                        detail = a_share.LAST_ERROR or "报表接口返回空数据（可能被限流或代码有误）"
                        st.warning(f"{code}: 未抓到数据 —— {detail}")
                    else:
                        upsert_facts(f)
                        prof = company.fetch_profile(code, "a_share")
                        upsert_profile(prof)
                        upsert_entities([{"entity_id": code, "name": prof["name"],
                                          "source": "a_share", "currency": "CNY",
                                          "industry": prof["industry"]}])
                        profiles.append(prof)
                        total += len(f)
                        st.success(f"{code}: 入库 {len(f)} 条")
                except Exception as e:
                    st.error(f"{code}: {e}")
            prog.progress((i + 1) / len(code_list))
        st.cache_data.clear()
        if profiles:
            st.session_state["last_profile"] = profiles[-1]
            st.caption("下面先认识这家公司，再看财务分析。")
            company_card(profiles[-1])

    st.divider()
    panel("港股采集", "支持中文名或 5 位代码，按配置汇率折算为人民币。")
    hk_query = st.text_input("公司名称或港股代码", value="腾讯控股",
                             help="支持中文名，如「腾讯控股」「阿里巴巴」", key="hk_query")
    hk_code, hk_label = pick_target(hk_query, "hk_share", "hk", "00700")
    c1, c2 = st.columns([3, 1])
    c1.caption(f"将抓取：**{hk_label}**")
    if c2.button("抓取港股", use_container_width=True):
        with st.spinner("抓取港股财务数据…"):
            try:
                f = hk_share.fetch(hk_code)
                if f.empty:
                    detail = hk_share.LAST_ERROR or "报表接口返回空数据（可能被限流或代码有误）"
                    st.warning(f"未抓到数据 —— {detail}")
                else:
                    upsert_facts(f)
                    prof = company.fetch_profile(hk_code, "hk_share")
                    upsert_profile(prof)
                    upsert_entities([{"entity_id": hk_code, "name": prof["name"],
                                      "source": "hk_share", "currency": "HKD",
                                      "industry": prof["industry"]}])
                    st.success(f"入库 {len(f)} 条")
                    st.cache_data.clear()
                    st.session_state["last_profile"] = prof
                    st.caption("下面先认识这家公司，再看财务分析。")
                    company_card(prof)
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
