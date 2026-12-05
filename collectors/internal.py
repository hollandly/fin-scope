"""自有财务采集器：读取 Excel/CSV。
约定模板：第一列为科目名，其余列为报告期（YYYY-MM-DD）。
用户可在 config/accounts.yaml 的 internal 段补充科目映射，或在数据库 account_mapping 表维护。
"""
from pathlib import Path
import pandas as pd
from pipeline.normalize import normalize_facts, load_yaml


def fetch(file_path: str, entity_id: str = "SELF", currency: str = "CNY") -> pd.DataFrame:
    p = Path(file_path)
    if not p.exists():
        raise FileNotFoundError(p)
    if p.suffix.lower() in (".xlsx", ".xls"):
        df = pd.read_excel(p, sheet_name=0)
    else:
        df = pd.read_csv(p)
    return _parse(df, entity_id, currency)


def _parse(df: pd.DataFrame, entity_id: str, currency: str) -> pd.DataFrame:
    import re
    cols = [c for c in df.columns if re.match(r"^\d{4}-\d{2}-\d{2}$", str(c))]
    records = []
    for _, row in df.iterrows():
        raw = str(row.iloc[0]).strip()
        if not raw or raw == "nan":
            continue
        for c in cols:
            val = pd.to_numeric(row[c], errors="coerce")
            if pd.isna(val):
                continue
            period = str(c)
            records.append({
                "entity_id": entity_id,
                "period": period,
                "fiscal_year": int(period[:4]),
                "report_type": "annual" if period.endswith("12-31") else "interim",
                "raw_account": raw,
                "value": float(val),
                "currency": currency,
            })
    return normalize_facts(pd.DataFrame(records), source="internal", convert_currency=(currency != "CNY"))


def template() -> pd.DataFrame:
    """返回空白模板供用户下载填写。"""
    accounts = load_yaml("accounts.yaml")["standard_accounts"]
    data = {"科目": list(accounts.values())}
    for c in ["2023-12-31", "2024-12-31", "2025-12-31"]:
        data[c] = [None] * len(data["科目"])
    return pd.DataFrame(data)
