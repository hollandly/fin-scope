"""财务健康评分：五维度打分（0-100），每个维度按阈值映射。"""
import pandas as pd

# 维度 -> (指标, 方向 good_high/good_low, 区间下限, 上限)
RULES = {
    "盈利能力": [
        ("roe", "high", 0.05, 0.25),
        ("net_margin", "high", 0.02, 0.20),
        ("gross_margin", "high", 0.10, 0.60),
    ],
    "成长能力": [
        ("revenue_yoy", "high", -0.10, 0.30),
        ("net_income_yoy", "high", -0.20, 0.40),
    ],
    "偿债能力": [
        ("current_ratio", "high", 0.8, 2.5),
        ("debt_ratio", "low", 0.30, 0.80),
    ],
    "营运能力": [
        ("asset_turnover", "high", 0.2, 1.5),
    ],
    "现金流": [
        ("cash_quality", "high", 0.2, 1.2),
    ],
}


def _score_one(v, direction, lo, hi):
    if v is None or v != v:
        return None
    if direction == "high":
        s = (v - lo) / (hi - lo)
    else:
        s = (hi - v) / (hi - lo)
    return max(0, min(100, s * 100))


def score_row(row: pd.Series) -> dict:
    result = {}
    for dim, rules in RULES.items():
        scores = []
        for metric, direction, lo, hi in rules:
            v = row.get(metric)
            s = _score_one(v, direction, lo, hi)
            if s is not None:
                scores.append(s)
        result[dim] = sum(scores) / len(scores) if scores else None
    valid = [v for v in result.values() if v is not None]
    result["总分"] = sum(valid) / len(valid) if valid else None
    return result


def score_all(df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for _, r in df.iterrows():
        s = score_row(r)
        s["entity_id"] = r["entity_id"]
        s["period"] = r["period"]
        rows.append(s)
    return pd.DataFrame(rows)


def grade(total: float) -> tuple[str, str]:
    if total >= 80:
        return "优秀", "ok"
    if total >= 65:
        return "良好", "info"
    if total >= 50:
        return "一般", "warn"
    return "偏弱", "danger"
