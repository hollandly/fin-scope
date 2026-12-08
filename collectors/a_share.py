"""A 股采集器：AkShare 三大报表（新浪源），统一报告期为累计口径。"""
import inspect
import re
import pandas as pd

try:
    import akshare as ak
except ImportError:
    ak = None

from pipeline.normalize import normalize_facts

# AkShare stock_financial_report_sina 的报表类型
REPORTS = ["资产负债表", "利润表", "现金流量表"]


def _sina_symbol(code: str) -> str:
    code = str(code).strip()
    if code[:2].lower() in ("sh", "sz", "bj"):
        return code
    return ("sh" if code.startswith("6") else "sz") + code


LAST_ERROR = ""


def _call_report(symbol: str, rpt: str) -> pd.DataFrame:
    """兼容 AkShare 新旧签名。"""
    global LAST_ERROR
    fn = ak.stock_financial_report_sina
    params = inspect.signature(fn).parameters
    try:
        if "symbol" in params:
            return fn(symbol=symbol, indicator=rpt)
        if "stock" in params:
            return fn(stock=symbol, indicator=rpt)
        return fn(symbol, rpt)
    except Exception as e:
        LAST_ERROR = f"{type(e).__name__}: {e}"
        raise


def fetch(code: str, years: int = 5) -> pd.DataFrame:
    """抓取一只 A 股近 N 年的三大报表，返回统一事实表。"""
    global LAST_ERROR
    LAST_ERROR = ""
    if ak is None:
        raise RuntimeError("akshare 未安装，请先 pip install -r requirements.txt")

    symbol = _sina_symbol(code)
    frames = []
    for rpt in REPORTS:
        try:
            df = _call_report(symbol, rpt)
        except Exception as e:
            print(f"[warn] {code} {rpt} 抓取失败: {e}")
            continue
        if df is None or df.empty:
            continue
        frames.append(_parse_report(df, code, rpt))

    if not frames:
        return pd.DataFrame()
    raw = pd.concat(frames, ignore_index=True)
    raw = raw.drop_duplicates(subset=["period", "raw_account"], keep="last")
    return normalize_facts(raw, source="a_share")


def _parse_report(df: pd.DataFrame, code: str, report: str) -> pd.DataFrame:
    # 新浪报表是宽表：行 = 报告日(如 20260930)，列 = 科目
    account_cols = [c for c in df.columns if str(c) != "报告日"]
    records = []
    for _, row in df.iterrows():
        raw_date = str(row["报告日"]).strip()
        if not re.match(r"^\d{8}$", raw_date):
            continue
        period = f"{raw_date[:4]}-{raw_date[4:6]}-{raw_date[6:]}"
        report_type = "annual" if raw_date.endswith("1231") else (
            "interim" if raw_date.endswith("0630") else "quarterly")
        for acc in account_cols:
            val = pd.to_numeric(row[acc], errors="coerce")
            if pd.isna(val) or val == 0:
                continue
            records.append({
                "entity_id": code,
                "period": period,
                "fiscal_year": int(raw_date[:4]),
                "report_type": report_type,
                "raw_account": str(acc).strip(),
                "value": float(val),
                "currency": "CNY",
            })
    return pd.DataFrame(records)


def fetch_entity(code: str) -> dict:
    name = code
    try:
        info = ak.stock_individual_info_em(symbol=code)
        row = info.loc[info["item"] == "股票简称", "value"]
        if not row.empty:
            name = str(row.iloc[0])
    except Exception:
        pass
    return {"entity_id": code, "name": name, "source": "a_share", "currency": "CNY", "industry": None}
