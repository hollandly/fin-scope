"""港股采集器：AkShare 东方财富港股财务报表。港股以年报为主，币种多为 HKD。"""
import inspect
import re

import pandas as pd

try:
    import akshare as ak
except ImportError:
    ak = None

from pipeline.normalize import normalize_facts

LAST_ERROR = ""


def _call_report(code: str, indicator: str) -> pd.DataFrame:
    """兼容 AkShare 新旧签名，并返回可读错误。"""
    global LAST_ERROR
    fn = ak.stock_financial_hk_report_em
    params = inspect.signature(fn).parameters
    try:
        if "period" in params:  # 1.20+
            return fn(symbol=code, indicator=indicator, period="年度")
        if "stock" in params:   # 旧版
            return fn(stock=code, symbol=indicator, indicator="年度")
        return fn(code, indicator, "年度")
    except Exception as e:
        LAST_ERROR = f"{type(e).__name__}: {e}"
        raise


def fetch(code: str) -> pd.DataFrame:
    """code 为 5 位港股代码，如 00700。"""
    global LAST_ERROR
    LAST_ERROR = ""
    if ak is None:
        raise RuntimeError("akshare 未安装")
    frames = []
    for indicator in ["资产负债表", "利润表", "现金流量表"]:
        try:
            df = _call_report(code, indicator)
        except Exception as e:
            print(f"[warn] HK {code} {indicator}: {e}")
            continue
        if df is not None and not df.empty:
            parsed = _parse(df, code, indicator)
            if not parsed.empty:
                frames.append(parsed)
    if not frames:
        return pd.DataFrame()
    raw = pd.concat(frames, ignore_index=True)
    raw = raw.drop_duplicates(subset=["period", "raw_account"], keep="last")
    # 港股财报多为港币，换算到基准币种
    facts = normalize_facts(raw, source="hk_share", convert_currency=True)
    if facts.empty:
        return facts

    # 东财港股把资本开支记为负数（现金流出），统一为正数以便 FCF = OCF - capex
    capex_mask = facts["account"] == "capex"
    facts.loc[capex_mask, "value"] = facts.loc[capex_mask, "value"].abs()

    # 同一标准科目在同一期有多个原始科目（如归母净利/税后净利），按优先级保留一条
    priority = {
        "net_income": ["股东应占溢利", "本公司拥有人应占溢利", "Profit attributable to owners",
                       "年度溢利", "除税后溢利", "Profit for the year"],
        "total_equity": ["股东权益", "Total equity", "权益总额", "总权益"],
        "operating_cash_flow": ["经营业务现金净额", "Net cash from operating activities",
                                "经营活动所得现金净额", "经营产生现金"],
        "revenue": ["营业额", "Revenue", "Turnover", "收入", "收益"],
    }

    def rank(row):
        keys = priority.get(row["account"], [])
        return keys.index(row["raw_account"]) if row["raw_account"] in keys else len(keys)

    facts["_rank"] = facts.apply(rank, axis=1)
    facts = (facts.sort_values(["period", "account", "_rank"])
                  .drop_duplicates(subset=["period", "account"], keep="first")
                  .drop(columns="_rank")
                  .reset_index(drop=True))

    # 东财港股未单独披露营业成本，用 营收 - 毛利 补齐（供存货周转率使用）
    piv = facts.pivot_table(index="period", columns="account", values="value", aggfunc="last")
    if {"revenue", "gross_profit"}.issubset(piv.columns):
        oc = (piv["revenue"] - piv["gross_profit"]).dropna()
        if not oc.empty:
            add = pd.DataFrame({
                "entity_id": code,
                "period": oc.index,
                "fiscal_year": [int(p[:4]) for p in oc.index],
                "report_type": "annual",
                "account": "operating_cost",
                "raw_account": "推算(营收-毛利)",
                "value": oc.values,
                "currency": facts["currency"].iloc[0],
                "unit": "元",
                "source": "hk_share",
            })
            facts = pd.concat([facts, add], ignore_index=True)

    # 港股"融资成本"同时充当财务费用与利息费用，补齐利息保障倍数口径
    if (facts["account"] == "finance_expense").any() and not (facts["account"] == "interest_expense").any():
        fin = facts[facts["account"] == "finance_expense"].copy()
        fin["account"] = "interest_expense"
        fin["raw_account"] = "融资成本(利息口径)"
        facts = pd.concat([facts, fin], ignore_index=True)

    return facts.reset_index(drop=True)


def _parse(df: pd.DataFrame, code: str, report: str) -> pd.DataFrame:
    """解析东财港股长表：每行 = 报告期 × 项目 × 金额。"""
    if df is None or df.empty:
        return pd.DataFrame()

    # 新版（1.20+）长表结构
    if {"报告期", "项目名称", "金额"}.issubset(df.columns):
        records = []
        for _, row in df.iterrows():
            raw_account = str(row["项目名称"]).strip()
            if not raw_account or raw_account == "nan":
                continue
            val = pd.to_numeric(row["金额"], errors="coerce")
            if pd.isna(val) or val == 0:
                continue
            m = re.search(r"(20\d{2})-(\d{1,2})-(\d{1,2})", str(row["报告期"]))
            if not m:
                continue
            year, month, day = int(m.group(1)), int(m.group(2)), int(m.group(3))
            records.append({
                "entity_id": code,
                "period": f"{year}-{month:02d}-{day:02d}",
                "fiscal_year": year,
                "report_type": "annual",
                "raw_account": raw_account,
                "value": float(val),
                "currency": "HKD",
            })
        return pd.DataFrame(records)

    # 兼容旧版宽表：行=项目，列=报告期
    cols = list(df.columns)
    date_cols = [c for c in cols if re.search(r"\d{4}", str(c))]
    records = []
    for _, row in df.iterrows():
        raw_account = str(row.iloc[0]).strip()
        if not raw_account or raw_account == "nan":
            continue
        for c in date_cols:
            val = pd.to_numeric(row[c], errors="coerce")
            if pd.isna(val) or val == 0:
                continue
            m = re.search(r"(20\d{2})[-/年]?(\d{1,2})?", str(c))
            if not m:
                continue
            year, month = int(m.group(1)), int(m.group(2) or 12)
            period = f"{year}-{month:02d}-{'31' if month == 12 else '30'}"
            records.append({
                "entity_id": code,
                "period": period,
                "fiscal_year": year,
                "report_type": "annual" if str(c).find("中") < 0 and month == 12 else "interim",
                "raw_account": raw_account,
                "value": float(val),
                "currency": "HKD",
            })
    return pd.DataFrame(records)


def fetch_entity(code: str) -> dict:
    name = code
    try:
        if ak is not None:
            df = ak.stock_financial_hk_report_em(symbol=code, indicator="资产负债表", period="年度")
            if df is not None and not df.empty and "股票简称" in df.columns:
                name = str(df["股票简称"].iloc[0])
    except Exception:
        pass
    return {"entity_id": code, "name": name, "source": "hk_share", "currency": "HKD", "industry": None}
