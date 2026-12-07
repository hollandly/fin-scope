"""新增解读维度：商业模式识别、竞争力、季节性规律、财报粉饰信号。
纯规则驱动，不依赖 AI。所有入参为指标行 row 与历史 wide 表 history。
"""
import pandas as pd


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
    if v is None:
        return "—"
    a = abs(v)
    if a >= 1e8: return f"{v/1e8:.2f}亿"
    if a >= 1e4: return f"{v/1e4:.2f}万"
    return f"{v:.0f}"


# ========== 1. 商业模式识别 ==========
def business_model(row, history: pd.DataFrame) -> dict:
    """从毛利率/周转/费用/研发等特征判断公司属于哪类生意。"""
    gm = _v(row, "gross_margin")
    inv_days = _v(row, "inventory_days")
    ar_days = _v(row, "receivable_days")
    rd = _v(row, "rd_expense_ratio")
    sell = _v(row, "selling_expense_ratio")
    at = _v(row, "asset_turnover")
    cash_r = _v(row, "cash_ratio")
    dr = _v(row, "debt_ratio")

    scores = {
        "品牌溢价型": 0, "技术驱动型": 0, "高效零售型": 0,
        "重资产制造型": 0, "类金融/高杠杆型": 0,
    }
    evidence = []

    if gm is not None:
        if gm >= 0.5:
            scores["品牌溢价型"] += 3
            evidence.append(f"毛利率高达 {_pct(gm)}，产品有明显定价权")
        elif gm >= 0.3:
            scores["品牌溢价型"] += 1
        elif gm < 0.15:
            scores["高效零售型"] += 2
            scores["重资产制造型"] += 1
            evidence.append(f"毛利率仅 {_pct(gm)}，靠规模和周转取胜")

    if rd is not None:
        if rd >= 0.1:
            scores["技术驱动型"] += 3
            evidence.append(f"研发投入占收入 {_pct(rd)}，是技术导向生意")
        elif rd >= 0.05:
            scores["技术驱动型"] += 1

    if sell is not None and sell >= 0.15:
        scores["品牌溢价型"] += 2
        evidence.append(f"销售费用率 {_pct(sell)}，靠品牌营销和渠道驱动")

    if inv_days is not None:
        if inv_days >= 180:
            scores["品牌溢价型"] += 1
            evidence.append(f"存货要 {inv_days:.0f} 天才周转一次，产品可能需要陈化（如白酒）或库销慢")
        elif inv_days <= 45 and at and at >= 1:
            scores["高效零售型"] += 2
            evidence.append(f"存货 {inv_days:.0f} 天即周转，货物畅销")

    if ar_days is not None and ar_days <= 30:
        scores["高效零售型"] += 1
        evidence.append(f"应收账款 {ar_days:.0f} 天就收回，回款很快")

    if at is not None and at < 0.5:
        scores["重资产制造型"] += 2
        evidence.append(f"总资产周转率仅 {_num(at)}，资产偏重、投入大")
    elif at is not None and at >= 1.5:
        scores["高效零售型"] += 2
        evidence.append(f"总资产周转率 {_num(at)}，资产利用效率高")

    if dr is not None and dr >= 0.7:
        scores["类金融/高杠杆型"] += 3
        evidence.append(f"资产负债率 {_pct(dr)}，大量依靠负债经营")
    if cash_r is not None and cash_r >= 0.4 and dr is not None and dr >= 0.6:
        scores["类金融/高杠杆型"] += 1

    ranked = sorted(scores.items(), key=lambda x: x[1], reverse=True)
    top_name, top_score = ranked[0]
    if top_score == 0:
        return {"type": "特征不明显", "name": "生意特征不明显", "evidence": ["关键指标数据不足，难以判断商业模式"],
                "scores": scores, "confidence": "低"}

    desc_map = {
        "品牌溢价型": "靠品牌、定价权和渠道赚钱，毛利率高、营销投入大",
        "技术驱动型": "靠技术和研发壁垒赚钱，持续投入研发构筑护城河",
        "高效零售型": "靠高周转和规模效率赚钱，毛利薄但出货快、回款快",
        "重资产制造型": "靠产能和制造能力赚钱，投入大、周转慢、规模效应明显",
        "类金融/高杠杆型": "高度依赖负债经营，收益和风险都被杠杆放大",
    }
    confidence = "高" if top_score >= 5 else "中" if top_score >= 3 else "低"
    return {
        "type": top_name,
        "name": f"{top_name}生意",
        "desc": desc_map.get(top_name, ""),
        "evidence": evidence[:6],
        "scores": scores,
        "confidence": confidence,
    }


# ========== 2. 竞争力评估 ==========
def competitiveness(row, history: pd.DataFrame) -> dict:
    """多维度评估公司的竞争力护城河。"""
    gm = _v(row, "gross_margin")
    roe = _v(row, "roe")
    cq = _v(row, "cash_quality")
    rd = _v(row, "rd_expense_ratio")
    at = _v(row, "asset_turnover")
    dr = _v(row, "debt_ratio")

    pillars = []

    def add(name, score, desc):
        pillars.append({"name": name, "score": max(0, min(100, score)), "desc": desc})

    if gm is not None:
        add("定价权", min(100, gm / 0.6 * 100), f"毛利率 {_pct(gm)}，反映产品定价能力")
    if roe is not None:
        add("股东回报", min(100, roe / 0.25 * 100), f"ROE {_pct(roe)}，股东资金的使用效率")
    if cq is not None:
        add("现金转化", min(100, cq / 1.2 * 100), f"净现比 {_num(cq)}，利润转现金的能力")
    if rd is not None:
        add("技术壁垒", min(100, rd / 0.12 * 100), f"研发费用率 {_pct(rd)}，技术投入强度")
    if at is not None:
        add("运营效率", min(100, at / 1.5 * 100), f"总资产周转率 {_num(at)}，资产运转效率")
    if dr is not None:
        add("财务稳健", max(0, min(100, (0.8 - dr) / 0.6 * 100)), f"资产负债率 {_pct(dr)}，财务的稳健程度")

    # 毛利率稳定性（从历史看波动）
    if history is not None and "gross_margin" in history.columns and len(history) >= 3:
        gms = history["gross_margin"].dropna()
        if len(gms) >= 3:
            std = float(gms.std())
            stability = max(0, 100 - std * 400)
            add("盈利稳定", stability, f"毛利率历史波动标准差分 {std*100:.1f} 个百分点")

    if not pillars:
        return {"score": None, "level": "数据不足", "pillars": [], "verdict": "数据不足，无法评估竞争力。"}

    avg = sum(p["score"] for p in pillars) / len(pillars)
    strong = sorted(pillars, key=lambda x: x["score"], reverse=True)[:2]
    weak = sorted(pillars, key=lambda x: x["score"])[:2]
    if avg >= 75:
        level, verdict = "强", "多项指标领先，护城河较深，竞争力强"
    elif avg >= 55:
        level, verdict = "较强", "整体竞争力不错，个别维度仍有提升空间"
    elif avg >= 35:
        level, verdict = "中等", "竞争力处于行业中游，缺乏明显优势"
    else:
        level, verdict = "偏弱", "多项指标偏弱，竞争压力较大"
    return {
        "score": avg, "level": level, "pillars": pillars,
        "strong": [p["name"] for p in strong],
        "weak": [p["name"] for p in weak],
        "verdict": f"{verdict}。最强的是{','.join(p['name'] for p in strong)}，最薄弱的是{','.join(p['name'] for p in weak)}。",
    }


# ========== 3. 季节性规律 ==========
def seasonality(history: pd.DataFrame) -> dict:
    """从多期年报数据识别各季度的营收/利润贡献规律。
    中国财报是累计口径：Q1=3月，H1=6月，Q3=9月，全年=12月。
    单季 = 本期累计 - 上期累计。
    """
    if history is None or history.empty or "revenue" not in history.columns:
        return {"has_pattern": False, "quarters": [], "narrative": "历史数据不足，无法分析季节性。"}

    df = history.copy()
    df = df[df["period"].str.match(r"^\d{4}-\d{2}-\d{2}$")].copy()
    if df.empty:
        return {"has_pattern": False, "quarters": [], "narrative": "报告期格式异常，无法分析季节性。"}

    # 每年各报告期的营业收入（累计口径）
    def qtag(p):
        mmdd = p[5:]
        return {"03-31": "Q1", "06-30": "Q2累计", "09-30": "Q3累计", "12-31": "全年"}.get(mmdd, None)

    df["qtag"] = df["period"].map(qtag)
    df = df[df["qtag"].notna()]
    # 每个报告期取每个年度，按年分组
    by_year = {}
    for _, r in df.iterrows():
        y = int(r["period"][:4])
        by_year.setdefault(y, {})[r["qtag"]] = {"revenue": _v(r, "revenue"), "net_income": _v(r, "net_income")}

    # 计算单季营收占比（用最近 3 个完整年度）
    season_rev = {"Q1": [], "Q2": [], "Q3": [], "Q4": []}
    season_ni = {"Q1": [], "Q2": [], "Q3": [], "Q4": []}
    for y in sorted(by_year.keys())[-4:]:
        d = by_year[y]
        if "全年" not in d or d["全年"]["revenue"] is None:
            continue
        rev_full = d["全年"]["revenue"]
        ni_full = d["全年"]["net_income"]
        prev_rev = 0
        prev_ni = 0
        for qt, key in [("Q1", "Q1"), ("Q2累计", "Q2"), ("Q3累计", "Q3"), ("全年", "Q4")]:
            if qt not in d or d[qt]["revenue"] is None:
                prev_rev = None
                prev_ni = None
                break
            cur_rev = d[qt]["revenue"]
            cur_ni = d[qt]["net_income"]
            single_rev = cur_rev - prev_rev if prev_rev is not None else cur_rev
            if rev_full and rev_full != 0:
                season_rev[key].append(single_rev / rev_full)
            if cur_ni is not None and prev_ni is not None and ni_full and ni_full != 0:
                season_ni[key].append((cur_ni - prev_ni) / ni_full)
            prev_rev, prev_ni = cur_rev, cur_ni

    quarters = []
    qname = {"Q1": "一季度", "Q2": "二季度", "Q3": "三季度", "Q4": "四季度"}
    for q in ["Q1", "Q2", "Q3", "Q4"]:
        revs = [x for x in season_rev[q] if x is not None]
        nis = [x for x in season_ni[q] if x is not None]
        quarters.append({
            "quarter": q,
            "name": qname[q],
            "revenue_share": sum(revs) / len(revs) if revs else None,
            "profit_share": sum(nis) / len(nis) if nis else None,
            "samples": len(revs),
        })

    valid = [q for q in quarters if q["revenue_share"] is not None]
    if len(valid) < 2:
        return {"has_pattern": False, "quarters": quarters, "narrative": "缺少完整的分季度数据，暂无法判断季节性。"}

    top = max(valid, key=lambda x: x["revenue_share"])
    has_pattern = top["revenue_share"] >= 0.35
    if has_pattern:
        narrative = (f"营收有明显季节性，**{top['name']}**贡献了全年约 {top['revenue_share']*100:.0f}% 的营收，"
                     f"是全年最关键的两个季度之一，分析这家公司时要特别关注该季度的表现。")
    else:
        narrative = "全年各季度营收分布相对均衡，没有特别强的季节性集中。"

    # 利润是否存在错配（某季度利润占比远高于收入占比）
    mismatch = []
    for q in valid:
        if q["profit_share"] is not None and q["revenue_share"] and q["revenue_share"] > 0:
            diff = q["profit_share"] - q["revenue_share"]
            if diff > 0.15:
                mismatch.append(f"{q['name']}利润占比（{q['profit_share']*100:.0f}%）明显高于收入占比（{q['revenue_share']*100:.0f}%）")
    if mismatch:
        narrative += " 值得注意的是，" + "；".join(mismatch) + "，说明该季度盈利能力异常突出。"

    return {"has_pattern": has_pattern, "quarters": quarters, "narrative": narrative}


# ========== 4. 财报粉饰信号 ==========
def manipulation_signals(row, history: pd.DataFrame) -> dict:
    """识别常见的财报粉饰/风险信号，纯规则。"""
    signals = []

    def add(title, desc, severity):
        signals.append({"title": title, "desc": desc, "severity": severity})

    rec_yoy = _v(row, "receivable_yoy")
    rev_yoy = _v(row, "revenue_yoy")
    if rec_yoy is not None and rev_yoy is not None and rec_yoy - rev_yoy > 0.2:
        add("应收账款增速远超营收", f"应收增速 {_pct(rec_yoy)} 比营收增速 {_pct(rev_yoy)} 高出 {(rec_yoy-rev_yoy)*100:.0f} 个百分点，"
            "可能是放宽赊销条件换增长，收入质量存疑，需留意坏账风险。", "高")

    cq = _v(row, "cash_quality")
    if cq is not None and cq < 0.5:
        add("利润与现金流背离", f"净现比仅 {_num(cq)}，每赚 1 元账面利润只收回 {_num(cq)} 元现金，"
            "利润可能大量沉淀在应收账款或存货里，含金量偏低。", "高")

    gm_diff = _v(row, "gross_margin__yoy_diff")
    if gm_diff is not None and gm_diff < -0.05:
        add("毛利率异常下滑", f"毛利率同比下降 {abs(gm_diff)*100:.1f} 个百分点，"
            "可能是竞争加剧、原材料涨价或产品降价，需确认是否为行业共性。", "中")

    inv_ratio = _v(row, "inventory_ratio")
    inv_days = _v(row, "inventory_days")
    if inv_ratio is not None and inv_ratio > 0.3:
        add("存货占比偏高", f"存货占总资产 {_pct(inv_ratio)}，存货 {_num(inv_days)} 天才周转一次，"
            "若产品降价或过时，可能面临跌价损失。", "中")

    # 净利率与经营现金流方向背离
    ni_yoy = _v(row, "net_income_yoy")
    if ni_yoy is not None and ni_yoy > 0.3 and cq is not None and cq < 0.7:
        add("高增长但现金跟不上", f"净利润同比大增 {_pct(ni_yoy)}，但净现比只有 {_num(cq)}，"
            "利润高增长却没有相应现金流入，增长的可持续性需要验证。", "中")

    dr = _v(row, "debt_ratio")
    if dr is not None and dr > 0.8:
        add("负债率过高", f"资产负债率 {_pct(dr)}，财务杠杆很高，抗风险能力弱，"
            "一旦经营下滑，偿债压力会快速放大。", "高")

    # 毛利率异常高且波动大
    if history is not None and "gross_margin" in history.columns and len(history) >= 4:
        gms = history["gross_margin"].dropna()
        if len(gms) >= 4 and float(gms.mean()) > 0.4 and float(gms.std()) > 0.08:
            add("高毛利但波动剧烈", f"历史平均毛利率 {_pct(float(gms.mean()))} 但波动标准差达 {float(gms.std())*100:.1f} 个百分点，"
                "高毛利未能保持稳定，需确认定价权的真实性。", "低")

    if not signals:
        return {"count": 0, "high": 0, "level": "未见明显信号", "signals": [],
                "verdict": "本期未发现明显的财报粉饰或异常信号。"}

    high = sum(1 for s in signals if s["severity"] == "高")
    if high >= 2:
        level, verdict = "需重点关注", f"发现 {len(signals)} 个信号，其中 {high} 个为高风险，建议逐项核实。"
    elif high >= 1:
        level, verdict = "值得留意", f"发现 {len(signals)} 个信号，其中 {high} 个为高风险，需要留意。"
    else:
        level, verdict = "轻微", f"发现 {len(signals)} 个中低风险信号，整体可控。"
    return {"count": len(signals), "high": high, "level": level, "signals": signals, "verdict": verdict}


def analyze_all(row, history: pd.DataFrame) -> dict:
    return {
        "business_model": business_model(row, history),
        "competitiveness": competitiveness(row, history),
        "seasonality": seasonality(history),
        "manipulation": manipulation_signals(row, history),
    }
