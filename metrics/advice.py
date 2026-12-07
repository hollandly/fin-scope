"""行动建议引擎：把财务分析结论转成『该做什么』。
分三个优先级：立即处理(P0) / 重点关注(P1) / 长期优化(P2)。
每条建议包含：问题、数据证据、具体动作、观察指标。纯规则，不依赖 AI。
"""
from metrics.model import diagnose
from metrics.dimensions import analyze_all as dim_analyze
from metrics.deep_analysis import analyze_all as deep_analyze
from metrics.insights import strengths_and_risks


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


def _item(priority, title, evidence, action, watch):
    return {"priority": priority, "title": title, "evidence": evidence,
            "action": action, "watch": watch}


def build_advice(row, history, entity_id: str = "", period: str = "") -> dict:
    """生成分层行动建议 + 后续跟踪信号。"""
    d = diagnose(entity_id, period, row, history[history["period"].str.endswith("12-31")])
    dims = dim_analyze(row, history)
    deep = deep_analyze(row, history)
    p0, p1, p2 = [], [], []

    # ---------- 关键指标 ----------
    cq = _v(row, "cash_quality")
    rec_yoy = _v(row, "receivable_yoy")
    rev_yoy = _v(row, "revenue_yoy")
    ni_yoy = _v(row, "net_income_yoy")
    dr = _v(row, "debt_ratio")
    cr = _v(row, "current_ratio")
    gm = _v(row, "gross_margin")
    gm_diff = _v(row, "gross_margin__yoy_diff")
    rd = _v(row, "rd_expense_ratio")
    fcf = _v(row, "fcf")
    ar_days = _v(row, "receivable_days")
    inv_days = _v(row, "inventory_days")
    roe = _v(row, "roe")

    # ===== P0 立即处理：真实的风险信号 =====
    if cq is not None and cq < 0.5:
        p0.append(_item("P0", "利润没有变成现金，优先排查回款",
                        f"净现比仅 {_num(cq)}，每赚 1 元利润只收回 {_num(cq)} 元现金。",
                        "逐笔核对应收账款账龄，找出长期挂账客户；收紧赊销政策，对大额客户要求预付或缩短账期；评估是否需要计提坏账准备。",
                        "下季度净现比是否回升到 0.7 以上；应收账款周转天数是否下降。"))
    if rec_yoy is not None and rev_yoy is not None and rec_yoy - rev_yoy > 0.2:
        p0.append(_item("P0", "应收账款增速远超收入，警惕赊账冲量",
                        f"应收增速 {_pct(rec_yoy)}，营收增速 {_pct(rev_yoy)}，差 {(rec_yoy-rev_yoy)*100:.0f} 个百分点。",
                        "核查收入确认政策是否变宽松、是否有向关联方或信用差的客户压货；建立客户信用评级，超限停止发货。",
                        "应收/收入比值是否回落；经营现金流能否跟上净利润。"))
    if dr is not None and dr > 0.7:
        p0.append(_item("P0", "负债率过高，先排偿债风险",
                        f"资产负债率 {_pct(dr)}。",
                        "梳理未来 12 个月到期债务，确保现金覆盖；与银行沟通续贷/展期；暂缓大额资本开支和分红，优先降杠杆。",
                        "资产负债率是否降到 70% 以下；利息保障倍数是否保持 3 倍以上。"))
    if cr is not None and cr < 1:
        p0.append(_item("P0", "短期偿债有压力，补足流动性",
                        f"流动比率仅 {_num(cr)}，一年内到期债务超过流动资金。",
                        "盘活存货和应收、争取银行授信额度；必要时处置非核心资产；避免用短债投长期项目。",
                        "流动比率回升到 1.2 以上；现金比率是否改善。"))

    # ===== P1 重点关注：经营质量的改进点 =====
    if gm_diff is not None and gm_diff < -0.05:
        p1.append(_item("P1", "毛利率下滑，查清成本端",
                        f"毛利率同比下降 {abs(gm_diff)*100:.1f} 个百分点至 {_pct(gm)}。",
                        "拆分成本结构：是原材料涨价、产品降价，还是低毛利业务占比上升？针对性调价、优化采购或调整产品结构。",
                        "毛利率是否止跌；分产品毛利率变化。"))
    if rev_yoy is not None and ni_yoy is not None and rev_yoy > 0 and ni_yoy < 0:
        p1.append(_item("P1", "增收不增利，控制费用扩张",
                        f"营收涨 {_pct(rev_yoy)} 但净利跌 {_pct(ni_yoy)}。",
                        "逐项核对销售/管理/研发费用率，找出增长最快的一项；评估营销投入的产出比，砍掉低效支出。",
                        "净利率能否回升；费用率是否下降。"))
    if fcf is not None and fcf < 0:
        p1.append(_item("P1", "自由现金流为负，审视资本开支",
                        f"自由现金流 {_money(fcf)}。",
                        "评估在建项目的投资回报率（ROIC）是否高于资金成本；对低回报项目减速或暂停；优先保障正现金流的业务。",
                        "自由现金流何时转正；资本开支占营收比是否下降。"))
    if ar_days is not None and ar_days > 90:
        p1.append(_item("P1", "回款周期偏长，加强催收",
                        f"应收账款平均 {ar_days:.0f} 天才能收回。",
                        "对超期客户设置催收流程和停止供货阈值；考虑保理/票据等工具加速回款；将回款纳入销售考核。",
                        "应收账款周转天数是否降到 60 天以内。"))
    if inv_days is not None and inv_days > 180:
        p1.append(_item("P1", "存货周转慢，防止跌价损失",
                        f"存货平均 {inv_days:.0f} 天才周转一次。",
                        "区分是正常备货（如需要陈化的产品）还是滞销；对呆滞库存计提跌价准备；以销定产减少积压。",
                        "存货周转天数变化；存货跌价准备计提比例。"))

    # ===== P2 长期优化：可以做得更好 =====
    if roe is not None and roe < 0.1:
        p2.append(_item("P2", "股东回报偏低，寻找提升杠杆点",
                        f"ROE 仅 {_pct(roe)}。",
                        "用杜邦拆解看是净利率、周转率还是杠杆拖后腿：净利率低就提毛利控费用，周转慢就盘活资产，杠杆低可在稳健前提下适度负债。",
                        "ROE 是否逐年提升；杜邦三因子各自变化。"))
    if rd is not None and rd < 0.03:
        p2.append(_item("P2", "研发投入偏低，关注长期竞争力",
                        f"研发费用率仅 {_pct(rd)}。",
                        "若是技术型行业，需评估是否投入不足；结合同行研发费率对标，制定合理投入计划。",
                        "研发费用率的行业分位；新产品/专利产出。"))
    man = dims["manipulation"]
    if man["count"] == 0:
        p2.append(_item("P2", "财报质量良好，保持信息披露规范",
                        "本期未发现明显财报粉饰信号。",
                        "继续保持良好的回款和收入确认纪律；定期自查关联交易和收入质量。",
                        "每季度净现比、应收增速与营收增速的匹配度。"))

    # ===== 后续跟踪信号（未来 3-5 个最关键观察点） =====
    watch_signals = []
    if cq is not None and cq < 1:
        watch_signals.append(f"**净现比**：当前 {_num(cq)}，看是否回升到 1 附近——这是利润真伪的试金石。")
    if rec_yoy is not None and rev_yoy is not None:
        watch_signals.append(f"**应收 vs 收入增速**：当前应收 {_pct(rec_yoy)} / 收入 {_pct(rev_yoy)}，两者差距是收入质量的温度计。")
    if gm is not None:
        watch_signals.append(f"**毛利率**：当前 {_pct(gm)}，看能否稳定或回升，反映定价权是否稳固。")
    if dr is not None:
        watch_signals.append(f"**资产负债率**：当前 {_pct(dr)}，关注是否继续上升。")
    if fcf is not None:
        watch_signals.append(f"**自由现金流**：当前 {_money(fcf)}，转正并保持是财务健康的重要标志。")
    if roe is not None:
        watch_signals.append(f"**ROE**：当前 {_pct(roe)}，结合杜邦归因看驱动因素是否健康。")
    watch_signals = watch_signals[:5]

    # ===== 总体建议一句话 =====
    total = len(p0) + len(p1) + len(p2)
    if p0:
        headline = f"当前有 {len(p0)} 项需要立即处理的问题，另有 {len(p1)} 项重点关注和 {len(p2)} 项长期优化——建议优先解决 P0 项。"
    elif p1:
        headline = f"没有需要立即处理的危机，但有 {len(p1)} 项值得重点关注的改进点、{len(p2)} 项长期优化建议。"
    else:
        headline = f"财务状况整体稳健，暂无 P0/P1 级问题，有 {len(p2)} 项长期优化建议可稳步推进。"

    return {
        "headline": headline,
        "p0": p0, "p1": p1, "p2": p2,
        "watch_signals": watch_signals,
        "total": total,
        "counts": {"P0": len(p0), "P1": len(p1), "P2": len(p2)},
    }
