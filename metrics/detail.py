"""全量明细与异动归因：逐科目、逐期、同比、占比、变动榜。"""
import pandas as pd
from storage.db import read_facts
from pipeline.normalize import ACCOUNTS

REPORT_GROUPS = {
    "利润表": ["revenue", "operating_cost", "gross_profit", "selling_expense",
              "admin_expense", "rd_expense", "finance_expense", "tax_surcharge",
              "operating_profit", "total_profit", "net_income", "interest_expense"],
    "资产负债表": ["cash", "accounts_receivable", "inventory", "current_assets",
                  "total_assets", "current_liabilities", "total_liabilities", "total_equity"],
    "现金流量表": ["operating_cash_flow", "capex"],
}


def _money(v):
    if v is None or v != v:
        return "—"
    a = abs(v)
    if a >= 1e8: return f"{v/1e8:.2f}亿"
    if a >= 1e4: return f"{v/1e4:.2f}万"
    return f"{v:.0f}"


def full_detail_table(entity_id: str, report: str = "利润表", periods: int = 8) -> pd.DataFrame:
    """返回全量明细：行=科目，列=各期数值。"""
    facts = read_facts(entity_id)
    if facts.empty:
        return pd.DataFrame()
    keys = REPORT_GROUPS.get(report, [])
    sub = facts[facts["account"].isin(keys)].copy()
    if sub.empty:
        return pd.DataFrame()
    all_periods = sorted(sub["period"].unique())[-periods:]
    table = sub[sub["period"].isin(all_periods)].pivot_table(
        index="account", columns="period", values="value", aggfunc="last")
    table = table.reindex([k for k in keys if k in table.index])
    names = {k: v for k, v in ACCOUNTS["standard_accounts"].items()}
    table.index = [f"{names.get(i, i)} ({i})" for i in table.index]
    return table


def period_over_period(entity_id: str, period: str, report: str = "利润表") -> pd.DataFrame:
    """单期同比明细：本期/上期/变动额/变动率/占收入比。"""
    facts = read_facts(entity_id)
    if facts.empty:
        return pd.DataFrame()
    keys = REPORT_GROUPS.get(report, [])
    sub = facts[facts["account"].isin(keys)].copy()

    def vals(p):
        return dict(zip(sub[sub["period"] == p]["account"], sub[sub["period"] == p]["value"]))

    cur, prev = vals(period), vals(_prev_period(facts, period))
    revenue = cur.get("revenue") or prev.get("revenue")
    names = {k: v for k, v in ACCOUNTS["standard_accounts"].items()}
    rows = []
    for k in keys:
        c, p = cur.get(k), prev.get(k)
        if c is None and p is None:
            continue
        chg = (c - p) if (c is not None and p is not None) else None
        rate = (chg / abs(p)) if (chg is not None and p not in (None, 0)) else None
        rows.append({
            "科目": names.get(k, k),
            "本期": c,
            "上期": p,
            "变动额": chg,
            "变动率": rate,
            "占营收比": (c / revenue) if (c is not None and revenue) else None,
        })
    return pd.DataFrame(rows)


def _prev_period(facts: pd.DataFrame, period: str) -> str | None:
    """找上一年度同一报告期（如 2024-12-31 -> 2023-12-31）。"""
    periods = sorted(facts["period"].unique())
    if period not in periods:
        return None
    mmdd = period[4:]
    year = int(period[:4]) - 1
    target = f"{year}{mmdd}"
    return target if target in periods else None


def top_movers(entity_id: str, period: str, n: int = 8) -> list[dict]:
    """找出本期变动最大的科目，附白话解读。"""
    rows = []
    for report in REPORT_GROUPS:
        df = period_over_period(entity_id, period, report)
        if df.empty:
            continue
        for _, r in df.iterrows():
            if r["变动率"] is None or r["变动率"] != r["变动率"]:
                continue
            rows.append({
                "科目": r["科目"],
                "变动率": r["变动率"],
                "变动额": r["变动额"],
                "报表": report,
            })
    rows.sort(key=lambda x: abs(x["变动率"]), reverse=True)
    out = []
    for r in rows[:n]:
        direction = "增长" if r["变动率"] > 0 else "下降"
        out.append({
            "科目": r["科目"],
            "text": f"{r['科目']} 同比{direction} {abs(r['变动率'])*100:.1f}%（变动 {_money(r['变动额'])}）",
            "rate": r["变动率"],
            "report": r["报表"],
        })
    return out
