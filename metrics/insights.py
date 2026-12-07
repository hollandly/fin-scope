"""规则洞察引擎：不依赖 AI，自动给公司画像、找亮点、找风险、做因果分析。"""
import pandas as pd


def _v(row, key):
    v = row.get(key)
    return v if v is not None and v == v else None


def _pct(v, digits=1):
    return f"{v*100:.{digits}f}%" if v is not None else "—"


def _yuan(v, digits=0):
    """把比例转成"每100元里X元"的安全表述，None 不报错。"""
    return f"{v*100:.{digits}f}" if v is not None else "—"


def _num(v, digits=2):
    return f"{v:.{digits}f}" if v is not None else "—"


def _money(v):
    if v is None:
        return "—"
    if abs(v) >= 1e8:
        return f"{v/1e8:.2f}亿"
    if abs(v) >= 1e4:
        return f"{v/1e4:.2f}万"
    return f"{v:.0f}"


# ---------- 公司画像 ----------
def company_profile(row: pd.Series, history: pd.DataFrame) -> dict:
    """从数据推断公司类型画像。"""
    tags = []
    gm = _v(row, "gross_margin")
    if gm is not None:
        if gm >= 0.5: tags.append(("超高毛利", "产品有很强的定价权或品牌溢价"))
        elif gm >= 0.3: tags.append(("较高毛利", "生意本身赚钱能力不错"))
        elif gm >= 0.15: tags.append(("中等毛利", "典型的制造业/贸易利润率"))
        else: tags.append(("低毛利", "靠走量或成本控制取胜"))

    rd = _v(row, "rd_expense_ratio")
    if rd is not None:
        if rd >= 0.1: tags.append(("研发驱动", f"研发投入占收入 {_pct(rd)}，技术导向"))
        elif rd >= 0.03: tags.append(("重视研发", f"研发投入占收入 {_pct(rd)}"))

    sell = _v(row, "selling_expense_ratio")
    if sell is not None and sell >= 0.15:
        tags.append(("营销驱动", f"销售费用占收入 {_pct(sell)}，靠品牌和渠道打天下"))

    dr = _v(row, "debt_ratio")
    if dr is not None:
        if dr <= 0.3: tags.append(("低杠杆", "几乎不靠借钱，家底扎实"))
        elif dr >= 0.7: tags.append(("高杠杆", "大量依赖借款，风险收益都被放大"))

    inv_days = _v(row, "inventory_days")
    if inv_days is not None:
        if inv_days >= 365: tags.append(("长周期库存", f"存货平均 {inv_days:.0f} 天才周转一次，可能是需要陈化的产品（如白酒）或库销慢"))
        elif inv_days <= 60: tags.append(("快周转", f"存货 {inv_days:.0f} 天就周转一次，货很畅销"))

    cash_r = _v(row, "cash_ratio")
    if cash_r is not None and cash_r >= 0.3:
        tags.append(("现金充裕", f"货币资金占总资产 {_pct(cash_r)}，手头很宽裕"))

    rev = _v(row, "revenue_yoy")
    ni = _v(row, "net_income_yoy")
    if rev is not None and ni is not None:
        if rev >= 0.2 and ni >= 0.2: tags.append(("高速成长", "营收和利润都在快速增长"))
        elif rev < 0 and ni < 0: tags.append(("收缩期", "营收和利润都在下滑"))
        elif rev > 0 and ni < 0: tags.append(("增收不增利", "生意做大了但赚钱变少了，要查成本费用"))

    # 规模
    rev_abs = _v(row, "revenue")
    scale = "—"
    if rev_abs is not None:
        if rev_abs >= 1e11: scale = "超大型企业（年营收千亿级）"
        elif rev_abs >= 1e10: scale = "大型企业（年营收百亿级）"
        elif rev_abs >= 1e9: scale = "中型企业（年营收十亿级）"
        else: scale = "小型企业"

    return {"scale": scale, "tags": tags}


# ---------- 亮点与风险 ----------
def strengths_and_risks(row: pd.Series) -> tuple[list[dict], list[dict]]:
    """基于规则找亮点和风险，每条含现象+数字+解读。"""
    strengths, risks = [], []

    def add(target, cond, title, detail):
        if cond:
            target.append({"title": title, "detail": detail})

    gm = _v(row, "gross_margin")
    add(strengths, gm is not None and gm >= 0.5, "毛利率极高",
        f"毛利率 {_pct(gm)}，每卖 100 元能留下 {_yuan(gm)} 元毛利，产品定价权强。")
    add(risks, gm is not None and gm < 0.15, "毛利率偏低",
        f"毛利率仅 {_pct(gm)}，赚钱空间薄，成本控制压力大。")

    roe = _v(row, "roe")
    add(strengths, roe is not None and roe >= 0.2, "股东回报优秀",
        f"ROE {_pct(roe)}，股东每投 100 元年赚回 {_yuan(roe)} 元。")
    add(risks, roe is not None and roe < 0.05, "股东回报偏弱",
        f"ROE 仅 {_pct(roe)}，股东的钱没有高效利用。")

    dr = _v(row, "debt_ratio")
    add(strengths, dr is not None and dr <= 0.3, "负债很低",
        f"资产负债率 {_pct(dr)}，家底扎实，抗风险能力强。")
    add(risks, dr is not None and dr > 0.7, "负债偏高",
        f"资产负债率 {_pct(dr)}，超过七成家当是借来的，下滑时压力会放大。")

    cq = _v(row, "cash_quality")
    add(strengths, cq is not None and cq >= 1, "利润含金量高",
        f"净现比 {_num(cq)}，账面每赚 1 元利润，实际收回 {_num(cq)} 元现金。")
    add(risks, cq is not None and cq < 0.5, "利润含金量低",
        f"净现比仅 {_num(cq)}，利润里很多是应收账款，钱没真正到手。")

    cr = _v(row, "current_ratio")
    add(risks, cr is not None and cr < 1, "短期偿债压力",
        f"流动比率 {_num(cr)}，一年内要还的债比手头流动资金还多。")

    rev_y = _v(row, "revenue_yoy")
    ni_y = _v(row, "net_income_yoy")
    add(strengths, rev_y is not None and rev_y >= 0.2, "营收快速增长",
        f"营收同比 {_pct(rev_y)}，生意在快速扩张。")
    add(risks, rev_y is not None and rev_y < -0.1, "营收下滑",
        f"营收同比 {_pct(rev_y)}，生意在萎缩。")
    add(risks, rev_y is not None and ni_y is not None and rev_y > 0 and ni_y < 0,
        "增收不增利",
        f"营收涨 {_pct(rev_y)} 但利润跌 {_pct(ni_y)}，成本或费用增长快过收入。")

    sell = _v(row, "selling_expense_ratio")
    add(risks, sell is not None and sell >= 0.25, "销售费用高企",
        f"销售费用率 {_pct(sell)}，每 100 元收入有 {_yuan(sell)} 元花在营销上。")

    rd = _v(row, "rd_expense_ratio")
    add(strengths, rd is not None and rd >= 0.08, "研发投入大",
        f"研发费用率 {_pct(rd)}，持续投入技术壁垒。")

    cash_r = _v(row, "cash_ratio")
    add(strengths, cash_r is not None and cash_r >= 0.3, "现金储备厚",
        f"货币资金占总资产 {_pct(cash_r)}，弹药充足。")

    fcf = _v(row, "fcf")
    add(strengths, fcf is not None and fcf > 0, "自由现金流为正",
        f"自由现金流 {_money(fcf)}，赚的钱满足经营后还有富余。")
    add(risks, fcf is not None and fcf < 0, "自由现金流为负",
        f"自由现金流 {_money(fcf)}，赚的钱都投回去了，暂无富余。")

    return strengths, risks


# ---------- 因果分析：净利率为什么变 ----------
def margin_causal(row: pd.Series) -> list[str]:
    """用杜邦式拆解解释净利率变化的原因。"""
    out = []
    gm_diff = _v(row, "gross_margin__yoy_diff")
    sell_diff = _v(row, "selling_expense_ratio__yoy_diff")
    admin_diff = _v(row, "admin_expense_ratio__yoy_diff")
    rd_diff = _v(row, "rd_expense_ratio__yoy_diff")
    nm_diff = _v(row, "net_margin__yoy_diff")

    if nm_diff is None:
        return ["缺少同比数据，无法做因果分析。"]

    direction = "上升" if nm_diff > 0 else "下降"
    out.append(f"净利率同比{direction} {abs(nm_diff)*100:.1f} 个百分点，下面是拆出来的原因：")

    if gm_diff is not None:
        out.append(f"- 毛利率变化：{gm_diff*100:+.1f} 个百分点 → "
                   f"{'产品赚得更多了' if gm_diff > 0 else '产品赚得少了'}，这是{'利好' if gm_diff > 0 else '拖累'}净利率的主要因素。")
    if sell_diff is not None:
        out.append(f"- 销售费用率变化：{sell_diff*100:+.1f} 个百分点 → "
                   f"{'营销投入加大' if sell_diff > 0 else '营销费用节省'}。")
    if admin_diff is not None:
        out.append(f"- 管理费用率变化：{admin_diff*100:+.1f} 个百分点 → "
                   f"{'管理成本上升' if admin_diff > 0 else '管理效率提升'}。")
    if rd_diff is not None:
        out.append(f"- 研发费用率变化：{rd_diff*100:+.1f} 个百分点 → "
                   f"{'加大研发（短期压利润，长期看技术）' if rd_diff > 0 else '研发投入减少'}。")

    # 归因结论
    factors = [(abs(gm_diff or 0), "毛利率"), (abs(sell_diff or 0), "销售费用"),
               (abs(admin_diff or 0), "管理费用"), (abs(rd_diff or 0), "研发费用")]
    factors.sort(reverse=True)
    if factors and factors[0][0] > 0.001:
        out.append(f"**主导因素：{factors[0][1]}** —— 它解释了净利率变动的最大部分。")

    return out


# ---------- 趋势判断 ----------
def trend_judgment(history: pd.DataFrame) -> list[str]:
    """看多年趋势，给出判断。"""
    if len(history) < 3:
        return ["历史数据不足 3 期，无法判断长期趋势。"]
    out = []
    annual = history[history["period"].str.endswith("12-31")].sort_values("period")
    if len(annual) < 2:
        annual = history.sort_values("period")
    annual = annual.tail(10)

    for key, name in [("roe", "ROE"), ("gross_margin", "毛利率"),
                      ("net_margin", "净利率"), ("debt_ratio", "资产负债率")]:
        if key not in annual.columns:
            continue
        vals = [(r["period"][:4], r[key]) for _, r in annual.iterrows() if r[key] == r[key]]
        if len(vals) < 2:
            continue
        first, last = vals[0][1], vals[-1][1]
        chg = (last - first) * 100
        if abs(chg) < 1:
            out.append(f"- {name}：{vals[0][0]}→{vals[-1][0]} 基本持平（{chg:+.1f} 个百分点），表现稳定。")
        elif chg > 0:
            out.append(f"- {name}：{vals[0][0]} {first*100:.1f}% → {vals[-1][0]} {last*100:.1f}%，"
                       f"累计提升 {chg:.1f} 个百分点，{'持续改善' if all(vals[i][1] <= vals[i+1][1] for i in range(len(vals)-1)) else '整体向上但有波动'}。")
        else:
            out.append(f"- {name}：{vals[0][0]} {first*100:.1f}% → {vals[-1][0]} {last*100:.1f}%，"
                       f"累计下降 {abs(chg):.1f} 个百分点，{'持续恶化' if all(vals[i][1] >= vals[i+1][1] for i in range(len(vals)-1)) else '整体向下但有波动'}。")
    return out


# ---------- 利润漏斗 ----------
def profit_funnel(row: pd.Series) -> list[dict]:
    """从营收到净利润，每一层剩多少、被什么扣掉。"""
    rev = _v(row, "revenue")
    if not rev:
        return []
    items = [
        ("营业收入", rev, "起点"),
        ("营业成本", -(_v(row, "operating_cost") or 0), "直接生产成本"),
        ("毛利润", _v(row, "gross_profit") or 0, "卖货赚的差价"),
        ("销售费用", -(_v(row, "selling_expense") or 0), "打广告、给销售提成"),
        ("管理费用", -(_v(row, "admin_expense") or 0), "办公室、管理层工资"),
        ("研发费用", -(_v(row, "rd_expense") or 0), "技术研发投入"),
        ("财务费用", -(_v(row, "finance_expense") or 0), "借款利息等"),
        ("营业利润", _v(row, "operating_profit") or 0, "主营业务赚的钱"),
        ("净利润", _v(row, "net_income") or 0, "最终落袋的钱"),
    ]
    return [{"name": n, "value": v, "pct_of_revenue": v / rev, "note": note} for n, v, note in items if v != 0]
