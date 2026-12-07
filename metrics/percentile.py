"""同行百分位：把每个指标放到同行组里算排名和分位数。"""
import pandas as pd
from pipeline.normalize import load_yaml
from metrics.engine import build_wide, add_yoy, compute
from storage.db import read_facts

METRICS_CFG = load_yaml("metrics.yaml")
PEERS = load_yaml("peers.yaml")

COMPARE_METRICS = ["gross_margin", "net_margin", "roe", "roa", "debt_ratio",
                   "current_ratio", "asset_turnover", "cash_quality",
                   "revenue_yoy", "net_income_yoy", "fcf_margin", "rd_expense_ratio"]


def peer_snapshot() -> pd.DataFrame:
    """所有主体最新一期的指标快照。"""
    facts = read_facts()
    if facts.empty:
        return pd.DataFrame()
    wide = compute(add_yoy(build_wide(facts)))
    return wide.sort_values("period").groupby("entity_id").tail(1)


def find_group(entity_id: str) -> tuple[str, list[str]]:
    """找到主体所属的同行组。"""
    for name, members in PEERS.get("groups", {}).items():
        if isinstance(members, list) and entity_id in members:
            return name, members
    return "", []


def relative_position(entity_id: str, snapshot: pd.DataFrame | None = None) -> pd.DataFrame:
    """计算目标主体在同行组里每个指标的百分位与排名。"""
    if snapshot is None:
        snapshot = peer_snapshot()
    if snapshot.empty or entity_id not in set(snapshot["entity_id"]):
        return pd.DataFrame()

    group_name, members = find_group(entity_id)
    # 没配同行组时，用全部主体作为参照
    pool_ids = members if members else list(snapshot["entity_id"].unique())
    pool = snapshot[snapshot["entity_id"].isin(pool_ids)]

    rows = []
    for m in COMPARE_METRICS:
        if m not in pool.columns:
            continue
        vals = pool[m].dropna()
        if vals.empty:
            continue
        target = snapshot[snapshot["entity_id"] == entity_id][m].iloc[0]
        if target != target:
            continue
        rank = int((vals > target).sum()) + 1
        pct = (vals < target).mean() * 100
        rows.append({
            "指标": METRICS_CFG["metrics"].get(m, {}).get("name", m),
            "本主体": target,
            "同行中位数": vals.median(),
            "同行最高": vals.max(),
            "同行最低": vals.min(),
            "排名": f"{rank}/{len(vals)}",
            "百分位": pct,
            "评价": _grade(pct, m) if len(vals) >= 3 else "样本不足",
            "样本数": len(vals),
        })
    return pd.DataFrame(rows)


def _grade(pct: float, key: str) -> str:
    low_is_good = key in ("debt_ratio",)
    score = 100 - pct if low_is_good else pct
    if score >= 80: return "领先"
    if score >= 60: return "偏上"
    if score >= 40: return "中游"
    if score >= 20: return "偏下"
    return "落后"
