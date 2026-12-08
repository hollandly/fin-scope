"""经营建议引擎：基于财务分析短板，给出五个方向的经营改进建议。
与 advice.py（风险处置 P0/P1/P2）不同，这里聚焦"怎么把生意做得更好"——
提升盈利 / 加快周转 / 优化负债 / 改善现金 / 稳健成长。
每条含：现状、问题、具体动作、预期效果。纯规则驱动。
"""
from metrics.financial_review import _v, _pct, _num


def _item(direction, title, status, problem, actions, effect):
    return {"direction": direction, "title": title, "status": status,
            "problem": problem, "actions": actions, "effect": effect}


def build_business_advice(row, review: dict) -> dict:
    """生成经营建议，按五个方向分组。"""
    scores = review["scores"]
    pano = review["panorama"]
    dupont = review["dupont"]
    weak = review["weakness"]
    advice = {d: [] for d in ["提升盈利", "加快周转", "优化负债", "改善现金", "稳健成长"]}

    gm, nm, roe = _v(row, "gross_margin"), _v(row, "net_margin"), _v(row, "roe")
    sell, admin, rd = _v(row, "selling_expense_ratio"), _v(row, "admin_expense_ratio"), _v(row, "rd_expense_ratio")
    at = _v(row, "asset_turnover")
    ar_days, inv_days, cash_cycle = _v(row, "receivable_days"), _v(row, "inventory_days"), _v(row, "cash_cycle")
    cq, fcf_margin = _v(row, "cash_quality"), _v(row, "fcf_margin")
    dr, cr = _v(row, "debt_ratio"), _v(row, "current_ratio")
    rev_yoy, ni_yoy = _v(row, "revenue_yoy"), _v(row, "net_income_yoy")

    # ===== 提升盈利 =====
    if gm is not None and gm < 0.3:
        advice["提升盈利"].append(_item(
            "提升盈利", "提高产品毛利空间",
            f"毛利率 {_pct(gm)}",
            "产品赚的差价偏薄，生意做得辛苦。",
            ["梳理成本结构，找出占比最高的成本项重点议价或替代",
             "对低毛利产品提价或缩减，把资源集中到高毛利产品",
             "打造差异化卖点，增强定价权"],
            "毛利率每提升 1 个百分点，净利率通常能同步改善"))
    if sell is not None and sell >= 0.15:
        advice["提升盈利"].append(_item(
            "提升盈利", "提升营销投入产出比",
            f"销售费用率 {_pct(sell)}",
            " marketing 花钱多，要确认花得值。",
            ["按渠道/客户核算获客成本和回报，砍掉低效投放",
             "把费用向高转化渠道集中，建立投放效果追踪",
             "用老客户复购降低获客成本"],
            "费用率下降能直接增厚净利率"))
    if nm is not None and nm < 0.08:
        advice["提升盈利"].append(_item(
            "提升盈利", "控制期间费用，守住净利率",
            f"净利率 {_pct(nm)}",
            "收入扣完各种开销后剩得不多。",
            ["逐项审视管理/财务费用，压缩非必要支出",
             "建立费用预算与审批机制，费用增速不高于收入增速",
             "提高人效，避免人员冗余"],
            "费用效率提升，净利率有望回升"))

    # ===== 加快周转 =====
    if ar_days is not None and ar_days > 60:
        advice["加快周转"].append(_item(
            "加快周转", "加快应收账款回款",
            f"应收平均 {ar_days:.0f} 天收回",
            "钱压在客户手里，影响资金周转。",
            ["建立客户信用分级，对低信用客户缩短账期或要求预付",
             "设专人催收，对逾期账款设停止供货阈值",
             "对优质大客户用保理/票据加速回款"],
            "回款周期缩短能释放大量流动资金"))
    if inv_days is not None and inv_days > 120:
        advice["加快周转"].append(_item(
            "加快周转", "优化存货管理",
            f"存货平均 {inv_days:.0f} 天周转",
            "货压在仓库占用资金，还有跌价风险。",
            ["以销定产，减少盲目备货",
             "对呆滞库存及时促销或计提跌价，避免越压越久",
             "若属正常陈化（酒/陈皮等）则保持，但严控规模"],
            "存货周转加快能降低资金占用和跌价损失"))
    if at is not None and at < 0.6:
        advice["加快周转"].append(_item(
            "加快周转", "提升资产使用效率",
            f"总资产周转率 {_num(at)}",
            "资产偏重，同样的资产创造的收入偏少。",
            ["处置闲置或低效资产，减轻资产包袱",
             "提高现有产能利用率，摊薄固定成本",
             "新投资先测算回报周期，避免盲目扩张资产"],
            "资产周转提升是 ROE 增长的重要来源"))

    # ===== 优化负债 =====
    if dr is not None and dr > 0.6:
        advice["优化负债"].append(_item(
            "优化负债", "稳妥降低负债水平",
            f"资产负债率 {_pct(dr)}",
            "借钱偏多，风险收益被放大。",
            ["制定降杠杆计划，用经营现金流逐步还债",
             "暂缓高负债的新项目扩张",
             "优化债务结构，用长期低息债替换短期高息债"],
            "负债率下降能增强抗风险能力，降低利息支出"))
    if cr is not None and cr < 1.3:
        advice["优化负债"].append(_item(
            "优化负债", "补足短期流动性",
            f"流动比率 {_num(cr)}",
            "短期偿债缓冲不足。",
            ["保留合理的现金安全垫",
             "盘活应收和存货，加快资金回笼",
             "提前安排银行授信额度备用"],
            "流动性改善能避免短期资金链紧张"))
    if not advice["优化负债"]:
        advice["优化负债"].append(_item(
            "优化负债", "保持当前稳健的资本结构",
            f"负债率 {_pct(dr)}，流动比率 {_num(cr)}",
            "负债水平健康，短期偿债无忧。",
            ["维持现有杠杆水平，不盲目加债",
             "利用低杠杆优势，在回报确定的项目上适度融资扩大"],
            "稳健的财务结构是抵御周期波动的底气"))

    # ===== 改善现金 =====
    if cq is not None and cq < 1:
        advice["改善现金"].append(_item(
            "改善现金", "提高利润的现金含量",
            f"净现比 {_num(cq)}",
            "账面利润没有全部变成现金。",
            ["强化回款管理，把回款纳入销售考核",
             "控制应收账款和存货的过快增长",
             "审慎确认收入，避免纸面利润"],
            "净现比回到 1 以上，利润质量才算扎实"))
    if fcf_margin is not None and fcf_margin < 0:
        advice["改善现金"].append(_item(
            "改善现金", "审视资本开支节奏",
            f"自由现金流率 {_pct(fcf_margin)}",
            "投入大于产出，自由现金流为负。",
            ["评估在建项目投资回报，暂缓低回报项目",
             "区分维持性投入和扩张性投入，优先保障前者",
             "确保扩张投入能带来足够的未来现金流入"],
            "自由现金流转正，才有余力分红和再投资"))

    # ===== 稳健成长 =====
    if rev_yoy is not None and ni_yoy is not None and rev_yoy > 0 and ni_yoy < rev_yoy:
        advice["稳健成长"].append(_item(
            "稳健成长", "改善增长质量，避免增收不增利",
            f"收入 +{_pct(rev_yoy)}，利润 {_pct(ni_yoy)}",
            "收入在涨，但利润没跟上。",
            ["找出拖累利润的成本费用项，重点管控",
             "不盲目追求规模，注重有利润的增长",
             "优化产品结构，提高高毛利产品占比"],
            "让利润增速跟上收入，增长才可持续"))
    if roe is not None and roe < 0.12:
        advice["稳健成长"].append(_item(
            "稳健成长", "多管齐下提升股东回报",
            f"ROE {_pct(roe)}",
            "帮股东赚钱的能力偏弱。",
            ["从杜邦三因子入手：提净利率、加快周转、适度用杠杆",
             "把资源集中到回报率最高的业务",
             "减少低效资产，提高整体资本效率"],
            "ROE 稳步提升，股东价值才能真正增长"))
    if not advice["稳健成长"]:
        advice["稳健成长"].append(_item(
            "稳健成长", "巩固当前成长态势",
            f"收入 {_pct(rev_yoy)}，ROE {_pct(roe)}",
            "成长和回报表现良好。",
            ["持续跟踪收入和利润的匹配度",
             "在核心业务上加大投入，构筑护城河",
             "关注行业变化，提前布局第二增长曲线"],
            "保持优势，避免增长停滞"))

    # ===== 总体经营方针 =====
    comp = scores.get("综合")
    if comp is not None and comp >= 70:
        headline = "整体财务健康，经营重点应从「补短板」转向「筑长板」——把优势业务做大，同时盯住增长质量。"
    elif comp is not None and comp >= 50:
        headline = "财务基本健康但有明显短板，经营重点应是「补短板 + 提效率」——优先改善最弱的两个能力维度。"
    else:
        headline = "财务压力较大，经营重点应是「先止血、再增效」——优先改善现金流和偿债能力，稳住基本盘。"

    priority = [w["name"] for w in weak["weak_dims"]]
    return {
        "headline": headline,
        "priority_dims": priority,
        "advice": advice,
        "total": sum(len(v) for v in advice.values()),
    }
