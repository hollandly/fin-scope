"""科目映射 + 币种换算 + 三源归一化。"""
from pathlib import Path
import yaml
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config"


def load_yaml(name: str):
    with open(CONFIG / name, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


ACCOUNTS = load_yaml("accounts.yaml")
PEERS = load_yaml("peers.yaml")


def account_map(source: str) -> dict:
    """返回 {原始科目名: 标准科目key}，合并配置文件与数据库里的自定义映射。"""
    cfg = dict(ACCOUNTS.get(source, {}) or {})
    try:
        from storage.db import connect
        conn = connect()
        rows = conn.execute("SELECT raw_account,standard_key FROM account_mapping WHERE source=?", (source,)).fetchall()
        conn.close()
        cfg.update(dict(rows))
    except Exception:
        pass
    return cfg


def to_base_currency(value: float, currency: str) -> float:
    fx = PEERS.get("fx", {})
    base = PEERS.get("base_currency", "CNY")
    if currency == base:
        return value
    key = f"{currency}_{base}"
    if key in fx:
        return value * fx[key]
    reverse = f"{base}_{currency}"
    if reverse in fx and fx[reverse]:
        return value / fx[reverse]
    raise ValueError(f"缺少汇率配置: {currency} -> {base}")


def normalize_facts(df: pd.DataFrame, source: str, convert_currency: bool = True) -> pd.DataFrame:
    """原始事实表 -> 统一事实表。
    输入列: entity_id, period, fiscal_year, report_type, raw_account, value, currency[, unit]
    """
    df = df.copy()
    mapping = account_map(source)
    df["account"] = df["raw_account"].map(mapping)
    df = df.dropna(subset=["account"])
    df = df[df["account"].isin(ACCOUNTS["standard_accounts"].keys())]

    if convert_currency:
        df["value_cny"] = df.apply(lambda r: to_base_currency(r["value"], r["currency"]), axis=1)
        df["value"] = df["value_cny"]
        df["currency"] = PEERS.get("base_currency", "CNY")

    df["unit"] = df.get("unit", "元")
    df["source"] = source
    return df[["entity_id", "period", "fiscal_year", "report_type", "account",
               "raw_account", "value", "currency", "unit", "source"]]
