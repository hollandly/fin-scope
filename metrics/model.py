"""内置财务分析模型：不依赖外部 AI，纯统计/规则生成深度结论。
包含：趋势外推、盈利质量、风险评分、杜邦归因、成长质量、综合诊断。
"""
import numpy as np
import pandas as pd


def _v(row, k):
    v = row.get(k)
    return v if v is not None and v == v else None


def _pct(v, d=1):
    return f"{v*100:.{d}f}%" if v is not None else "—"


def _num(v, d=2):
    return f"{v:.{d}f}" if v is not None else "—"


# ---------- 1. 趋势外推模型 ----------
def trend_forecast(annual: pd.DataFrame, key: str, years: int = 2) -> dict:
    """用近 N 年年报做线性趋势外推，给出预测值和置信判断。"""
    d = annual[annual["period"].str.endswith("12-31")].sort_values("period")
    d = d[d[key].notna()].tail(6)
    if len(d) < 3:
        return {"ok": False, "reason": "历史数据不足 3 年"}
    y = d[key].values.astype(float)
    n = len(y)
    x = np.arange(n)
    slope, intercept = np.polyfit(x, y, 1)
    preds = []
    for i in range(1, years + 1):
        preds.append({"year": int(d["period"].iloc[-1][:4]) + i, "value": slope * (n - 1 + i) + intercept})
    # 拟合优度
    yhat = slope * x + intercept
    ss_res = ((y - yhat) ** 2).sum()
    ss_tot = ((y - y.mean()) ** 2).sum()
    r2 = 1 - ss_res / ss_tot if ss_tot > 0 else 0
    direction = "上升" if slope > 0 else "下降" if slope < 0 else "平稳"
    return {
        "ok": True,
        "direction": direction,
        "slope": slope,
        "r2": r2,
        "history": [{"year": int(p[:4]), "value": float(v)} for p, v in zip(d["period"], y)],
        "forecast": preds,
        "reliable": r2 >= 0.6,
    }


# ---------- 2. 盈利质量模型 ----------
def earnings_quality(row: pd.Series) -> dict:
    """盈利质量 = 毛利率稳定性 × 现金含量 × 费用效率。"""
    gm = _v(row, "gross_margin")
    cq = _v(row, "cash_quality")
    sell = _v(row, "selling_expense_ratio")
    admin = _v(row, "admin_expense_ratio")
    rd = _v(row, "rd_expense_ratio")

    parts = []
    if gm is not None:
        score = min(100, gm / 0.5 * 100)
        parts.append(("毛利空间", score, f"毛利率 {_pct(gm)}"))
    if cq is not None:
        score = min(100, cq / 1.2 * 100)
        parts.append(("现金含量", score, f"净现比 {_num(cq)}"))
    if sell is not None and admin is not None:
        burden = sell + admin + (rd or 0)
        score = max(0, 100 - burden / 0.3 * 100)
        parts.append(("费用效率", score, f"三费合计占收入 {_pct(burden)}"))

    total = sum(s for _, s, _ in parts) / len(parts) if parts else None
    return {
        "score": total,
        "parts": parts,
        "verdict": _quality_verdict(total),
    }


def _quality_verdict(score):
    if score is None: return "数据不足，无法评估"
    if score >= 80: return "盈利质量优秀：高毛利、现金充足、费用可控"
    if score >= 60: return "盈利质量良好：整体健康，局部可优化"
    if score >= 40: return "盈利质量一般：存在明显短板"
    return "盈利质量偏弱：需要重点关注现金和费用"


# ---------- 3. 财务风险评分 ----------
def risk_score(row: pd.Series) -> dict:
    """风险评分（0-100，越高越危险）。"""
    risks = []
    dr = _v(row, "debt_ratio")
    cr = _v(row, "current_ratio")
    cq = _v(row, "cash_quality")
    ic = _v(row, "interest_coverage")

    if dr is not None:
        s = max(0, min(100, (dr - 0.3) / 0.5 * 100))
        risks.append(("负债风险", s, f"资产负债率 {_pct(dr)}"))
    if cr is not None:
        s = max(0, min(100, (2 - cr) / 1.5 * 100))
        risks.append(("流动性风险", s, f"流动比率 {_num(cr)}"))
    if cq is not None:
        s = max(0, min(100, (1.2 - cq) / 1.0 * 100))
        risks.append(("现金风险", s, f"净现比 {_num(cq)}"))
    if ic is not None:
        s = max(0, min(100, (5 - ic) / 4 * 100))
        risks.append(("利息风险", s, f"利息保障倍数 {_num(ic)}"))

    total = sum(s for _, s, _ in risks) / len(risks) if risks else None
    return {
        "score": total,
        "parts": risks,
        "level": _risk_level(total),
    }


def _risk_level(score):
    if score is None: return "无法评估"
    if score <= 20: return "低风险"
    if score <= 40: return "中低风险"
    if score <= 60: return "中等风险"
    if score <= 80: return "较高风险"
    return "高风险"


# ---------- 4. 杜邦归因模型 ----------
def dupont_attribution(row: pd.Series) -> dict:
    """ROE 变动的三因子归因：净利率、周转率、权益乘数。"""
    roe_d = _v(row, "roe__yoy_diff")
    nm, at, em = _v(row, "net_margin"), _v(row, "asset_turnover"), _v(row, "equity_multiplier")
    nm_d = _v(row, "net_margin__yoy_diff")
    at_d = _v(row, "asset_turnover__yoy_diff")
    em_d = _v(row, "equity_multiplier__yoy_diff")

    if None in (roe_d, nm, at, em, nm_d, at_d, em_d):
        return {"ok": False, "reason": "归因所需数据不完整"}

    # 连环替代法
    base = nm_d * at * em
    mid1 = (nm + nm_d) * at_d * em
    mid2 = (nm + nm_d) * (at + at_d) * em_d
    contributions = [
        ("盈利能力（净利率）", base),
        ("运营效率（周转率）", mid1),
        ("财务杠杆（权益乘数）", mid2),
    ]
    total = sum(c for _, c in contributions)
    dominant = max(contributions, key=lambda x: abs(x[1]))
    return {
        "ok": True,
        "roe_change": roe_d,
        "contributions": contributions,
        "dominant": dominant[0],
        "explanation": _dupont_explain(dominant[0], dominant[1], roe_d),
    }


def _dupont_explain(factor, value, total):
    sign = "推高" if value > 0 else "拉低"
    pct = abs(value / total) * 100 if total else 0
    return f"ROE 同比变动 {_pct(total)}，主要由**{factor}**{sign}，贡献了约 {pct:.0f}% 的变动。"


# ---------- 5. 成长质量模型 ----------
def growth_quality(row: pd.Series) -> dict:
    """成长质量：营收增长与利润增长是否匹配，是否靠赊账驱动。"""
    rev, ni = _v(row, "revenue_yoy"), _v(row, "net_income_yoy")
    rec = _v(row, "receivable_yoy")
    if rev is None or ni is None:
        return {"ok": False, "reason": "增长数据不足"}

    gap = ni - rev
    if rev > 0 and ni > 0 and gap > 0.05:
        verdict, level = "优质成长：利润增速快过收入，规模效应显现", "优秀"
    elif rev > 0 and ni > 0:
        verdict, level = "稳健成长：收入利润同步增长", "良好"
    elif rev > 0 and ni < 0:
        verdict, level = "增收不增利：成本或费用侵蚀利润", "警惕"
    elif rev < 0 and ni > 0:
        verdict, level = "减收增利：可能在收缩业务或降本增效", "观察"
    else:
        verdict, level = "双重下滑：营收和利润都在萎缩", "危险"

    receivable_warning = False
    if rec is not None and rev is not None and rec > rev + 0.2:
        receivable_warning = True
        verdict += "；且应收账款增速远超收入，增长质量存疑"

    return {
        "ok": True,
        "revenue_growth": rev,
        "profit_growth": ni,
        "gap": gap,
        "verdict": verdict,
        "level": level,
        "receivable_warning": receivable_warning,
    }


# ---------- 6. 综合诊断 ----------
def diagnose(entity: str, period: str, row: pd.Series, annual: pd.DataFrame) -> dict:
    """生成完整的结构化诊断。"""
    return {
        "entity": entity,
        "period": period,
        "earnings_quality": earnings_quality(row),
        "risk": risk_score(row),
        "dupont": dupont_attribution(row),
        "growth": growth_quality(row),
        "forecast_revenue": trend_forecast(annual, "revenue"),
        "forecast_roe": trend_forecast(annual, "roe"),
    }
