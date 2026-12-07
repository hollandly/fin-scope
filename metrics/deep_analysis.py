"""深度财务分析：现金流解剖、资产质量、盈利成色、成长复利。
纯规则驱动，基于指标行 row 与历史 wide 表。所有结论带数字证据。
"""
import numpy as np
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


def _annual(history: pd.DataFrame) -> pd.DataFrame:
    if history is None or history.empty:
        return pd.DataFrame()
    a = history[history["period"].str.endswith("12-31")].sort_values("period")
    return a if not a.empty else history.sort_values("period")


def _cagr(first, last, years):
    if first is None or last is None or years <= 0 or first <= 0:
        return None
    try:
        return (last / first) ** (1 / years) - 1
    except Exception:
        return None


# ========== 1. 现金流解剖 ==========
def cash_flow_dissection(row, history: pd.DataFrame) -> dict:
    """三维度看现金流：造血能力、再投资强度、自由现金。"""
    cfo = _v(row, "operating_cash_flow")
    capex = _v(row, "capex")
    ni = _v(row, "net_income")
    rev = _v(row, "revenue")
    fcf = _v(row, "fcf")
    if fcf is None and cfo is not None and capex is not None:
        fcf = cfo - capex

    lines = []
    # 造血能力
    if cfo is not None:
        if cfo > 0:
            lines.append(f"经营活动净流入 **{_money(cfo)}**，主业本身在持续『造血』。")
        else:
            lines.append(f"经营活动净流出 **{_money(abs(cfo))}**，主业暂时在『失血』，需要靠外部资金或存量现金支撑。")
    if ni is not None and ni != 0 and cfo is not None:
        ratio = cfo / ni
        if ratio >= 1.2:
            judge = "赚到的钱不仅全部收回，还多回收了往年的欠款，利润质量很高"
        elif ratio >= 0.8:
            judge = "经营现金流和利润基本匹配，利润比较实在"
        elif ratio >= 0.5:
            judge = "有部分利润没变成现金，回款要盯紧"
        else:
            judge = "利润和现金流明显脱节，钱大量压在应收或存货里，这是需要重点核查的信号"
        lines.append(f"每赚 1 元利润，经营现金流收回 **{_num(ratio)} 元**——{judge}。")

    # 再投资强度
    if capex is not None and rev is not None and rev != 0:
        intensity = capex / rev
        if intensity > 0.15:
            judge = "资本开支很重，处于扩张或产能建设期，短期会压现金流，但可能为未来增长铺路"
        elif intensity > 0.05:
            judge = "有适度的资本投入，维持和扩大生意的正常水平"
        else:
            judge = "资本开支很轻，属于『轻资产』经营，赚的钱不太需要再投回去"
        lines.append(f"购置长期资产花了 **{_money(capex)}**，占营收 **{_pct(intensity)}**——{judge}。")

    # 自由现金
    if fcf is not None:
        if fcf > 0:
            lines.append(f"扣除维持经营的投入后，还剩 **{_money(fcf)} 自由现金**——这是能真正拿来分红、还债或再投资的钱。")
        else:
            lines.append(f"自由现金流为 **{_money(fcf)}**——赚的钱不够覆盖投入，成长期常见，但要确认投入能带来未来回报。")

    # 多年稳定性
    ann = _annual(history)
    cfo_series = [(r["period"][:4], _v(r, "operating_cash_flow")) for _, r in ann.iterrows()]
    cfo_series = [(y, v) for y, v in cfo_series if v is not None][-6:]
    if len(cfo_series) >= 3:
        pos = sum(1 for _, v in cfo_series if v > 0)
        trend = "逐年走高" if all(cfo_series[i][1] <= cfo_series[i+1][1] for i in range(len(cfo_series)-1)) else \
                "逐年走低" if all(cfo_series[i][1] >= cfo_series[i+1][1] for i in range(len(cfo_series)-1)) else "有波动"
        lines.append(f"\n近 {len(cfo_series)} 年经营现金流有 **{pos} 年为正**（{cfo_series[0][0]}→{cfo_series[-1][0]} 整体{trend}），"
                     f"{'造血持续性较好' if pos >= len(cfo_series)-1 else '造血稳定性不足，需寻找波动原因'}。")

    fcf_series = [(r["period"][:4], _v(r, "fcf")) for _, r in ann.iterrows()]
    fcf_series = [(y, v) for y, v in fcf_series if v is not None][-6:]
    if len(fcf_series) >= 3:
        pos = sum(1 for _, v in fcf_series if v > 0)
        lines.append(f"近 {len(fcf_series)} 年自由现金流有 **{pos} 年为正**，"
                     f"{'说明主业造血能覆盖扩张投入，财务较健康' if pos >= len(fcf_series)*0.7 else '多数年份自由现金为负，扩张对现金的消耗较大'}。")

    if not lines:
        return {"ok": False, "lines": ["现金流数据不足，无法解剖。"], "score": None}
    # 简单给个现金流质量分
    score = None
    if ni is not None and ni != 0 and cfo is not None:
        score = max(0, min(100, cfo / ni * 70))
        if fcf is not None and fcf > 0:
            score = min(100, score + 15)
        if capex is not None and rev is not None and rev != 0 and capex / rev < 0.1:
            score = min(100, score + 15)
    return {"ok": True, "lines": lines, "score": score,
            "cfo": cfo, "capex": capex, "fcf": fcf, "cfo_series": cfo_series, "fcf_series": fcf_series}


# ========== 2. 资产质量 ==========
def asset_quality(row, history: pd.DataFrame) -> dict:
    """看资产是不是『真资产』：现金含金量、沉淀资产、短期流动性。"""
    cash = _v(row, "cash")
    ar = _v(row, "accounts_receivable")
    inv = _v(row, "inventory")
    ca = _v(row, "current_assets")
    ta = _v(row, "total_assets")
    cl = _v(row, "current_liabilities")
    tl = _v(row, "total_liabilities")
    eq = _v(row, "total_equity")

    lines = []
    # 速动比率
    quick = (ca - inv) / cl if ca is not None and inv is not None and cl and cl != 0 else None
    if quick is not None:
        lines.append(f"**速动比率 {_num(quick)}**（扣掉存货后，1 元短期负债有多少流动资产顶着）："
                     f"{'短期偿债很稳' if quick >= 1.5 else '基本够用' if quick >= 1 else '偏紧，短期偿债要看存货变现' if quick >= 0.5 else '明显偏紧'}。")
    # 现金比率
    cash_ratio_cl = cash / cl if cash is not None and cl and cl != 0 else None
    if cash_ratio_cl is not None:
        lines.append(f"**现金比率 {_num(cash_ratio_cl)}**（手头现金直接能覆盖多少短期负债）："
                     f"{'现金充裕，即使不卖存货也能还清短期债务' if cash_ratio_cl >= 1 else '现金能覆盖部分短期债务' if cash_ratio_cl >= 0.3 else '现金偏少，短期偿债依赖经营回款'}。")

    # 沉淀资产
    if ar is not None and inv is not None and ta and ta != 0:
        stuck = (ar + inv) / ta
        judge = "沉淀在应收和存货里的资产不多，资产比较『轻快』" if stuck < 0.2 else \
                "约两成资产沉淀在应收和存货，需关注周转" if stuck < 0.4 else \
                "大量资产压在应收和存货上，资金占用重，周转风险较高"
        lines.append(f"应收 + 存货合计占总资产 **{_pct(stuck)}**——{judge}。")

    # 资产结构
    if cash is not None and ta and ta != 0:
        lines.append(f"货币资金占总资产 **{_pct(cash/ta)}**，"
                     f"{'现金储备厚实' if cash/ta >= 0.3 else '现金储备一般' if cash/ta >= 0.1 else '现金储备偏薄'}。")

    # 财务杠杆结构
    if tl is not None and eq is not None and eq > 0:
        de = tl / eq
        lines.append(f"负债是股东权益的 **{_num(de)} 倍**"
                     f"（权益占总资产 {_pct(eq/ta) if ta else '—'}），"
                     f"{'杠杆温和' if de <= 0.6 else '杠杆适中' if de <= 1.5 else '杠杆偏高，收益与风险同步放大'}。")

    # 多年趋势：应收/存货占比是否恶化
    ann = _annual(history)
    if len(ann) >= 3 and "receivable_ratio" in ann.columns:
        rr = [(r["period"][:4], _v(r, "receivable_ratio")) for _, r in ann.iterrows()]
        rr = [(y, v) for y, v in rr if v is not None][-5:]
        if len(rr) >= 3:
            rising = rr[-1][1] > rr[0][1] + 0.03
            lines.append(f"\n应收账款占总资产从 {rr[0][0]} 的 {_pct(rr[0][1])} 变为 {rr[-1][0]} 的 {_pct(rr[-1][1])}，"
                         f"{'占比明显上升，回款压力在累积' if rising else '占比稳定或下降，应收管理较好'}。")

    if not lines:
        return {"ok": False, "lines": ["资产明细数据不足，无法评估资产质量。"], "quick": None}
    return {"ok": True, "lines": lines, "quick": quick, "cash_ratio_cl": cash_ratio_cl,
            "stuck_ratio": (ar + inv) / ta if ar is not None and inv is not None and ta else None}


# ========== 3. 盈利成色 ==========
def earnings_color(row, history: pd.DataFrame) -> dict:
    """拆解利润的成色：主业占比、税负重、费用结构、毛利稳定性。"""
    rev = _v(row, "revenue")
    op = _v(row, "operating_profit")
    tp = _v(row, "total_profit")
    ni = _v(row, "net_income")
    tax = _v(row, "tax_surcharge")
    sell = _v(row, "selling_expense")
    admin = _v(row, "admin_expense")
    rd = _v(row, "rd_expense")
    fin = _v(row, "finance_expense")
    interest = _v(row, "interest_expense")

    lines = []
    # 主业占比
    if op is not None and tp is not None and tp != 0:
        share = op / tp
        if share >= 0.95:
            judge = "利润几乎全部来自主营业务，成色足、可持续"
        elif share >= 0.8:
            judge = "主业是利润主力，但有少量非经常损益"
        else:
            judge = "相当一部分利润来自非主营（投资收益/营业外等），持续性要打问号"
        lines.append(f"营业利润占利润总额 **{_pct(share)}**——{judge}。")

    # 税负
    if tp is not None and ni is not None and tp > 0:
        effective_tax = (tp - ni) / tp
        lines.append(f"实际所得税负约 **{_pct(effective_tax)}**（利润总额 {_money(tp)} → 净利润 {_money(ni)}），"
                     f"{'税负较低，可能享受税收优惠' if effective_tax < 0.15 else '税负处于正常水平' if effective_tax <= 0.3 else '税负偏高'}。")

    # 费用结构
    if rev and rev != 0:
        fees = [("销售", sell), ("管理", admin), ("研发", rd), ("财务", fin)]
        fee_lines = []
        for name, val in fees:
            if val is not None:
                fee_lines.append(f"{name} {_pct(val/rev)}")
        if fee_lines:
            lines.append("每 100 元收入的费用构成：" + "、".join(fee_lines) + "。")
        if rd is not None and rev:
            if rd / rev >= 0.1:
                lines.append("研发投入超过营收一成，属于技术驱动型，短期压利润但构筑长期壁垒。")

    # 利息保障
    if op is not None and interest is not None and interest > 0:
        cover = op / interest
        lines.append(f"利息保障倍数 **{_num(cover)}**（经营利润能覆盖多少倍利息）："
                     f"{'偿息毫无压力' if cover >= 10 else '偿息能力充足' if cover >= 5 else '需要留意利息负担'}。")

    # 毛利率稳定性
    ann = _annual(history)
    if len(ann) >= 4 and "gross_margin" in ann.columns:
        gms = [(_v(r, "period"), _v(r, "gross_margin")) for _, r in ann.iterrows()]
        gms = [(p, v) for p, v in gms if v is not None][-8:]
        if len(gms) >= 4:
            vals = [v for _, v in gms]
            std = float(np.std(vals))
            rng = max(vals) - min(vals)
            lines.append(f"\n近 {len(gms)} 年毛利率区间 **{_pct(min(vals))} ~ {_pct(max(vals))}**（波动 {rng*100:.1f} 个百分点），"
                         f"{'非常稳定，定价权牢固' if std < 0.02 else '有一定波动' if std < 0.05 else '波动较大，盈利能力不够稳定'}。")

    if not lines:
        return {"ok": False, "lines": ["盈利明细数据不足，无法拆解成色。"]}
    return {"ok": True, "lines": lines}


# ========== 4. 成长复利 ==========
def growth_compound(history: pd.DataFrame) -> dict:
    """看长期的成长速度与质量：营收/利润/权益的复合增速。"""
    ann = _annual(history)
    if len(ann) < 3:
        return {"ok": False, "lines": ["年报数据不足 3 年，无法计算长期复合增速。"]}

    metrics = [("revenue", "营业收入"), ("net_income", "净利润"),
               ("total_assets", "总资产"), ("total_equity", "股东权益")]
    rows = []
    for key, name in metrics:
        if key not in ann.columns:
            continue
        series = [(r["period"][:4], _v(r, key)) for _, r in ann.iterrows()]
        series = [(y, v) for y, v in series if v is not None and v > 0]
        if len(series) < 3:
            continue
        years = len(series) - 1
        cagr = _cagr(series[0][1], series[-1][1], years)
        if cagr is not None:
            rows.append({"指标": name, "起始": _money(series[0][1]), "最新": _money(series[-1][1]),
                         "跨度": f"{series[0][0]}-{series[-1][0]}", "年复合增速": _pct(cagr), "_cagr": cagr})

    lines = []
    if rows:
        lines.append("长期复合增速（年化）：\n")
        for r in rows:
            lines.append(f"- **{r['指标']}**：{r['起始']} → {r['最新']}（{r['跨度']}），年复合 **{r['年复合增速']}**。")
        # 利润 vs 收入增速对比
        cagr_map = {r["指标"]: r["_cagr"] for r in rows}
        if "营业收入" in cagr_map and "净利润" in cagr_map:
            gap = cagr_map["净利润"] - cagr_map["营业收入"]
            if gap > 0.02:
                lines.append(f"\n利润增速比收入快 **{gap*100:.1f} 个百分点**，长期看规模效应/盈利能力在提升，成长质量高。")
            elif gap < -0.02:
                lines.append(f"\n利润增速比收入慢 **{abs(gap)*100:.1f} 个百分点**，规模扩张没有同步转化为利润，需警惕『增收不增利』。")
            else:
                lines.append("\n利润与收入基本同步增长，成长较为均衡。")

    # 增长稳定性
    if "revenue" in ann.columns:
        revs = [(_v(r, "period"), _v(r, "revenue")) for _, r in ann.iterrows()]
        revs = [(p, v) for p, v in revs if v is not None]
        if len(revs) >= 4:
            yoys = []
            for i in range(1, len(revs)):
                if revs[i-1][1] and revs[i-1][1] > 0:
                    yoys.append((revs[i][0][:4], revs[i][1] / revs[i-1][1] - 1))
            yoys = yoys[-8:]
            if len(yoys) >= 3:
                neg = sum(1 for _, v in yoys if v < 0)
                lines.append(f"近 {len(yoys)} 年中有 **{neg} 年营收负增长**，"
                             f"{'成长连续性强' if neg == 0 else '成长有中断，存在周期性'}。")

    if not lines:
        return {"ok": False, "lines": ["成长数据不足，无法计算复合增速。"]}
    return {"ok": True, "lines": lines, "rows": rows}


def analyze_all(row, history: pd.DataFrame) -> dict:
    return {
        "cash_flow": cash_flow_dissection(row, history),
        "asset_quality": asset_quality(row, history),
        "earnings_color": earnings_color(row, history),
        "growth_compound": growth_compound(history),
    }
