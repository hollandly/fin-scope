"""港股采集器：AkShare 港股财务报表。港股以半年报为主，币种多为 HKD。"""
import pandas as pd

try:
    import akshare as ak
except ImportError:
    ak = None

from pipeline.normalize import normalize_facts


def fetch(code: str) -> pd.DataFrame:
    """code 为 5 位港股代码，如 00700。"""
    if ak is None:
        raise RuntimeError("akshare 未安装")
    frames = []
    for symbol in ["资产负债表", "利润表", "现金流量表"]:
        try:
            df = ak.stock_financial_hk_report_em(stock=code, symbol=symbol, indicator="年度")
        except Exception as e:
            print(f"[warn] HK {code} {symbol}: {e}")
            continue
        if df is not None and not df.empty:
            frames.append(_parse(df, code, symbol))
    if not frames:
        return pd.DataFrame()
    raw = pd.concat(frames, ignore_index=True)
    raw = raw.drop_duplicates(subset=["period", "raw_account"], keep="last")
    # 港股财报多为港币，换算到基准币种
    return normalize_facts(raw, source="hk_share", convert_currency=True)


def _parse(df: pd.DataFrame, code: str, report: str) -> pd.DataFrame:
    import re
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
            period = f"{year}-{month:02d}-{'31' if month==12 else '30'}"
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
    return {"entity_id": code, "name": code, "source": "hk_share", "currency": "HKD", "industry": None}
