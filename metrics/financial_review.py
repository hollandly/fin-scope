"""经典财务综合分析：用各类财务指标系统体检一家公司。
输出：五力评分 / 指标全景 / 共同比结构 / 水平趋势 / 杜邦五因素 / 可持续增长 / 经营短板诊断。
纯规则驱动，数字来自数据库，不依赖 AI。
"""
import pandas as pd
from pipeline.normalize import load_yaml

DICT = load_yaml("plain_explain.yaml")["dictionary"]
MCFG = load_yaml("metrics.yaml")


def _v(row, key):
    if row is None:
        return None
    v = row.get(key) if hasattr(row, "get") else None
    return v if v is not None and v == v else None


def _pct(v, d=1):
    return f"{v*100:.{d}f}%" if v is not None else "—"


def _num(v, d=2):
    return f"{v:.{d}f}" if v is not None else "—"


def _money(v):
    if v is None: return "—"
    a = abs(v)
    if a >= 1e8: return f"{v/1e8:.2f}亿"
    if a >= 1e4: return f"{v/1e4:.0f}万"
    return f"{v:.0f}"


def rate_metric(key: str, value):
    """按白话词典阈值给指标评级，返回 (等级, 分数0-100, 方向)。"""
    if value is None:
        return "数据不足", None, "—"
    d = DICT.get(key, {})
    lo, mid, hi = d.get("thresholds", [0, 1, 2])
    good = d.get("good_when", "high")
    if good == "low":
        # 越小越好
        if value <= lo: return "优秀", 90, "↓好"
        if value <= mid: return "良好", 75, "↓好"
        if value <= hi: return "一般", 55, "↓好"
        return "偏弱", 35, "↓好"
    # 越大越好
    if value >= hi: return "优秀", 90, "↑好"
    if value >= mid: return "良好", 72, "↑好"
    if value >= lo: return "一般", 52, "↑好"
    return "偏弱", 32, "↑好"


# 五大能力 -> 指标及权重
ABILITY = {
    "盈利能力": [("gross_margin", 0.25), ("net_margin", 0.3), ("roe", 0.3), ("roa", 0.15)],
    "成长能力": [("revenue_yoy", 0.5), ("net_income_yoy", 0.5)],
    "偿债能力": [("current_ratio", 0.3), ("debt_ratio", 0.4), ("interest_coverage", 0.3)],
    "营运能力": [("asset_turnover", 0.4), ("receivable_turnover", 0.3), ("inventory_turnover", 0.3)],
    "现金流": [("cash_quality", 0.6), ("fcf_margin", 0.4)],
}

# 指标全景分组（覆盖 metrics.yaml 全部指标）
PANORAMA = {
    "盈利能力": ["gross_margin", "net_margin", "operating_margin", "roe", "roa",
                 "selling_expense_ratio", "admin_expense_ratio", "rd_expense_ratio", "finance_expense_ratio"],
    "成长能力": ["revenue_yoy", "net_income_yoy", "receivable_yoy"],
    "偿债能力": ["current_ratio", "debt_ratio", "interest_coverage", "equity_ratio", "cash_ratio"],
    "营运能力": ["asset_turnover", "receivable_turnover", "inventory_turnover",
                 "receivable_days", "inventory_days", "cash_cycle", "inventory_ratio", "receivable_ratio"],
    "现金流": ["cash_quality", "fcf", "fcf_margin"],
}


def _fmt_value(key, value):
    cfg = MCFG["metrics"].get(key, {})
    f = cfg.get("format", "ratio")
    if f == "percent": return _pct(value)
    if f == "money": return _money(value)
    if f == "days": return f"{value:.0f} 天" if value is not None else "—"
    return _num(value)


def ability_scores(row) -> dict:
    """五力评分（0-100）。"""
    result = {}
    for ability, metrics in ABILITY.items():
        got, weight = 0.0, 0.0
        for key, w in metrics:
            v = _v(row, key)
            _, score, _ = rate_metric(key, v)
            if score is not None:
                got += score * w
                weight += w
        result[ability] = got / weight if weight > 0 else None
    valid = [v for v in result.values() if v is not None]
    result["综合"] = sum(valid) / len(valid) if valid else None
    return result


def panorama_table(row) -> pd.DataFrame:
    """指标全景表：分维度列出所有指标，带数值/评级/同比变化。"""
    rows = []
    for ability, keys in PANORAMA.items():
        for key in keys:
            cfg = MCFG["metrics"].get(key, {})
            v = _v(row, key)
            grade, score, direction = rate_metric(key, v)
            diff = _v(row, f"{key}__yoy_diff")
            yoy_cfg = cfg.get("format", "ratio")
            if diff is not None:
                diff_txt = (f"{diff*100:+.1f}pp" if yoy_cfg == "percent"
                            else f"{_money(diff)}" if yoy_cfg == "money" else f"{diff:+.2f}")
            else:
                diff_txt = "—"
            rows.append({
                "能力维度": ability,
                "指标": cfg.get("name", key),
                "key": key,
                "本期值": _fmt_value(key, v),
                "评级": grade,
                "得分": score,
                "同比变化": diff_txt,
                "方向": direction,
            })
    return pd.DataFrame(rows)


def common_size(row) -> dict:
    """共同比分析：利润表占营收、资产负债表占总资产。"""
    rev, ta = _v(row, "revenue"), _v(row, "total_assets")
    income_items = [
        ("营业成本", "operating_cost"), ("销售费用", "selling_expense"),
        ("管理费用", "admin_expense"), ("研发费用", "rd_expense"),
        ("财务费用", "finance_expense"), ("营业利润", "operating_profit"),
        ("净利润", "net_income"),
    ]
    balance_items = [
        ("货币资金", "cash"), ("应收账款", "accounts_receivable"), ("存货", "inventory"),
        ("流动资产", "current_assets"), ("流动负债", "current_liabilities"),
        ("总负债", "total_liabilities"), ("股东权益", "total_equity"),
    ]
    inc = []
    for name, key in income_items:
        v = _v(row, key)
        inc.append({"项目": name, "金额": _money(v),
                    "占营收": _pct(v/rev) if v is not None and rev else "—"})
    bal = []
    for name, key in balance_items:
        v = _v(row, key)
        bal.append({"项目": name, "金额": _money(v),
                    "占总资产": _pct(v/ta) if v is not None and ta else "—"})
    return {"income": inc, "balance": bal}


def horizontal_trend(history: pd.DataFrame, keys=None) -> pd.DataFrame:
    """水平趋势分析：近 N 年年报的定基指数（首年=100）。"""
    if keys is None:
        keys = ["revenue", "net_income", "total_assets", "total_equity", "roe", "gross_margin"]
    ann = history[history["period"].str.endswith("12-31")].sort_values("period").tail(8)
    if ann.empty:
        return pd.DataFrame()
    rows = []
    for key in keys:
        if key not in ann.columns:
            continue
        series = [(r["period"][:4], _v(r, key)) for _, r in ann.iterrows()]
        series = [(y, v) for y, v in series if v is not None]
        if len(series) < 2:
            continue
        base = series[0][1]
        if base in (None, 0):
            continue
        row = {"指标": MCFG["metrics"].get(key, {}).get("name", key)}
        for y, v in series:
            row[y] = f"{v/base*100:.0f}" if key not in ("roe", "gross_margin") else _pct(v)
        rows.append(row)
    return pd.DataFrame(rows)


def dupont_five(row) -> dict:
    """杜邦五因素分解：ROE = 税负率 × 利息负担 × 净利率 × 周转率 × 权益乘数。"""
    ni, tp = _v(row, "net_income"), _v(row, "total_profit")
    op = _v(row, "operating_profit")
    ie = _v(row, "interest_expense")
    rev = _v(row, "revenue")
    ta = _v(row, "total_assets")
    eq = _v(row, "total_equity")
    if None in (ni, tp, op, rev, ta, eq) or not all([tp, rev, ta, eq]):
        return {"ok": False, "reason": "杜邦五因素所需数据不完整"}
    tax_burden = ni / tp if tp else None           # 税负比率（净利润/利润总额）
    interest_burden = tp / op if op else None       # 利息负担（利润总额/营业利润）
    net_margin = ni / rev
    turnover = rev / ta
    leverage = ta / eq
    roe = net_margin * turnover * leverage
    parts = [
        ("税负比率", tax_burden, "交完税剩多少"),
        ("利息负担", interest_burden, "付完利息剩多少"),
        ("销售净利率", net_margin, "每块收入净赚多少"),
        ("资产周转率", turnover, "一块资产撬动多少收入"),
        ("权益乘数", leverage, "用了多少杠杆"),
    ]
    parts = [(n, v, d) for n, v, d in parts if v is not None]
    return {"ok": True, "roe": roe, "parts": parts,
            "formula": "ROE = 税负比率 × 利息负担 × 净利率 × 资产周转率 × 权益乘数"}


def sustainable_growth(row) -> dict:
    """可持续增长率 = ROE × 留存收益率（近似：用净利润与资产增长推算留存）。"""
    roe = _v(row, "roe")
    if roe is None:
        return {"ok": False, "reason": "ROE 数据不足"}
    # 没有分红数据时，用 ROE 直接给出"若全部留存"的上限
    return {"ok": True, "roe": roe,
            "max_growth": roe,
            "note": "在不再分红、不改变盈利能力和杠杆的情况下，公司靠自身利润能支撑的最大增长率约等于 ROE。"}


def diagnose_weakness(row, scores: dict, pano: pd.DataFrame,
                      dupont: dict) -> dict:
    """诊断经营短板：找出最弱的能力维度 + 评级偏弱的指标 + 杜邦拖累项。"""
    dims = {k: v for k, v in scores.items() if k != "综合" and v is not None}
    ranked = sorted(dims.items(), key=lambda x: x[1])
    weak_dims = [{"name": k, "score": v} for k, v in ranked[:2]]
    weak_metrics = pano[pano["评级"] == "偏弱"][["能力维度", "指标", "本期值", "方向"]] \
        if not pano.empty else pd.DataFrame()
    dupont_drag = []
    if dupont.get("ok"):
        for name, val, desc in dupont["parts"]:
            if name in ("销售净利率", "资产周转率") and val is not None:
                dupont_drag.append({"name": name, "value": val, "desc": desc})
    return {"weak_dims": weak_dims, "weak_metrics": weak_metrics, "dupont_drag": dupont_drag}


def review(entity: str, period: str, row: pd.Series, history: pd.DataFrame) -> dict:
    """生成完整综合财务分析。"""
    scores = ability_scores(row)
    pano = panorama_table(row)
    cs = common_size(row)
    trend = horizontal_trend(history)
    dupont = dupont_five(row)
    sg = sustainable_growth(row)
    weak = diagnose_weakness(row, scores, pano, dupont)
    return {
        "entity": entity, "period": period,
        "scores": scores, "panorama": pano,
        "common_size": cs, "trend": trend,
        "dupont": dupont, "sustainable": sg, "weakness": weak,
    }
