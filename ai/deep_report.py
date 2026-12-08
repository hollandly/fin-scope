"""整合式深度解读报告：把分散的分析能力串成一篇连贯、通俗的完整长文。
纯规则驱动，不依赖 AI。数字 100% 来自数据库。
章节：一句话结论 → 生意模式 → 赚钱能力 → 成长质量 → 现金含金量 →
      家底安全 → 运营效率 → 竞争力 → 同行定位 → 财报信号 → 未来看点 → 小白总结
"""
import pandas as pd

from metrics.model import diagnose
from metrics.insights import (company_profile, strengths_and_risks, margin_causal,
                              trend_judgment, profit_funnel)
from metrics.dimensions import analyze_all
from metrics.deep_analysis import analyze_all as deep_analyze
from metrics.advice import build_advice
from metrics.detail import top_movers
from metrics.percentile import relative_position, find_group
from metrics.health import score_all, grade
from metrics.investment_verdict import assess, to_markdown as invest_markdown
from ai.plain_report import fmt, DIMENSIONS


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
    if a >= 1e8: return f"{v/1e8:.2f}亿元"
    if a >= 1e4: return f"{v/1e4:.2f}万元"
    return f"{v:.0f}元"


def _md_table(headers, rows) -> str:
    """生成 Markdown 表格。"""
    if not rows:
        return "（暂无数据）"
    out = ["| " + " | ".join(headers) + " |",
           "| " + " | ".join(["---"] * len(headers)) + " |"]
    for r in rows:
        out.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(out)


def build_deep_report(entity_id: str, period: str, row: pd.Series,
                      history: pd.DataFrame, snapshot: pd.DataFrame | None = None,
                      market: str | None = None, profile: dict | None = None) -> dict:
    """生成完整深度解读报告。
    返回 {"markdown": str, "charts": {...}, "sections": [...]}。
    """
    annual = history[history["period"].str.endswith("12-31")]
    d = diagnose(entity_id, period, row, annual)
    eq, risk, dup, growth = d["earnings_quality"], d["risk"], d["dupont"], d["growth"]
    dims = analyze_all(row, history)
    profile = company_profile(row, history)
    strengths, risks = strengths_and_risks(row)
    causal = margin_causal(row)
    trend = trend_judgment(history)
    funnel = profit_funnel(row)
    movers = top_movers(entity_id, period) if entity_id else []
    deep = deep_analyze(row, history)
    advice = build_advice(row, history, entity_id, period)
    hr = score_all(history)
    sc = hr[hr["period"] == period]
    total = sc["总分"].iloc[0] if not sc.empty else None
    gtext, _ = grade(total) if total is not None and total == total else ("—", "")
    peer = relative_position(entity_id, snapshot) if snapshot is not None else pd.DataFrame()
    group_name, _ = find_group(entity_id)
    invest = assess(row, history, market=market, profile=profile,
                    signals=dims["manipulation"])

    out = []
    add = out.append
    sections = []

    # ===== 封面 =====
    add(f"# {entity_id} · 深度解读报告")
    add(f"**报告期：{period}　|　{profile['scale']}**\n")
    add("> 这是一份用大白话写成的公司体检报告。它会带你从「这是门什么生意」一路看到「未来要盯什么」，"
        "所有结论都来自财报数据的计算，不靠猜测。\n")

    # ===== 1. 一句话结论 =====
    sections.append("一句话结论")
    add("## 一、先看结论：这家公司现在怎么样？\n")
    if total is not None and total == total:
        add(f"综合健康得分 **{total:.0f} 分**（满分 100，评级 **{gtext}**）。")
    add(f"- **这门生意**：{dims['business_model']['name']}——{dims['business_model'].get('desc', '')}")
    add(f"- **赚钱能力**：{eq['verdict']}")
    add(f"- **财务状况**：风险等级 **{risk['level']}**（{risk['score']:.0f}/100，分数越低越安全）" if risk['score'] is not None
        else "- **财务状况**：数据不足，无法评估风险")
    add(f"- **成长成色**：{growth['verdict']}")
    add(f"- **竞争力**：{dims['competitiveness']['level']}——{dims['competitiveness']['verdict']}")
    if dims['manipulation']['count']:
        add(f"- **需要警惕**：发现 {dims['manipulation']['count']} 个财报信号（其中 {dims['manipulation']['high']} 个高风险），详见第十节。")
    add("")

    # ===== 2. 商业模式 =====
    sections.append("这是一门什么生意")
    add("## 二、这是一门什么生意？\n")
    bm = dims['business_model']
    add(f"从数据看，这是一家 **{bm['name']}**。{bm.get('desc', '')}\n")
    add("**判断依据（都是财报里的真实特征）：**\n")
    for e in bm['evidence']:
        add(f"- {e}")
    add(f"\n> 商业模式判断的把握程度：**{bm['confidence']}**。"
        "看懂一门生意的模式，比记住某个指标更重要——它决定了这家公司靠什么赚钱、怕什么风险。\n")

    # 公司画像标签
    add("**公司画像标签：**\n")
    tag_lines = [f"- **{t[0]}**：{t[1]}" for t in profile['tags']]
    add("\n".join(tag_lines) if tag_lines else "- 数据不足，暂无画像标签")
    add("")

    # ===== 3. 赚钱能力 =====
    sections.append("赚钱能力拆解")
    add("## 三、它到底有多能赚钱？\n")
    # 利润漏斗表
    if funnel:
        add("先沿着「钱是怎么一层层被扣掉的」走一遍——这就是利润漏斗：\n")
        rows = []
        for f in funnel:
            rows.append([f['name'], _money(f['value']), _pct(f['pct_of_revenue']), f['note']])
        add(_md_table(["环节", "金额", "占营收", "通俗解释"], rows))
        add("")
    # 盈利质量
    add(f"**盈利质量得分：{eq['score']:.0f}/100**" if eq['score'] is not None else "**盈利质量：数据不足**")
    for name, s, desc in eq['parts']:
        add(f"- {name}（{s:.0f}分）：{desc}")
    add("")
    # 因果分析
    add("**为什么净利率变了？（因果拆解）**\n")
    for line in causal:
        add(line if line.startswith("-") else f">{line}")
    add("")

    # ===== 4. 成长质量 =====
    sections.append("成长的成色")
    add("## 四、成长得快，但长得扎实吗？\n")
    if growth['ok']:
        add(f"- 营收同比：**{_pct(growth['revenue_growth'])}**")
        add(f"- 净利润同比：**{_pct(growth['profit_growth'])}**")
        add(f"- 利润增速比营收增速：**{_pct(growth['gap'])}**"
            f"（{'利润跑得更快，规模效应在显现' if growth['gap'] > 0 else '收入跑得更快，利润被成本费用吃掉了一部分'}）")
        add(f"\n**结论：{growth['verdict']}。**")
        if growth['receivable_warning']:
            add("\n> ⚠️ 特别提醒：应收账款增速明显快过收入，说明增长里可能有「赊账冲量」的成分，要打个问号。")
    else:
        add(growth.get('reason', '成长数据不足'))
    add("")
    # 异动榜
    if movers:
        add("**本期变动最大的几项：**\n")
        for m in movers[:6]:
            add(f"- {m['text']}")
        add("")

    # ===== 5. 现金含金量 =====
    sections.append("利润是真金白银吗")
    add("## 五、赚的是真钱，还是纸面富贵？\n")
    cq = _v(row, "cash_quality")
    fcf = _v(row, "fcf")
    add(f"账面净利润能不能变成口袋里的现金，是判断财报质量最关键的一关。\n")
    if cq is not None:
        if cq >= 1:
            judge = "非常扎实，赚到的利润都变成了真金白银，甚至还多收回了以前的欠款"
        elif cq >= 0.7:
            judge = "还不错，大部分利润都收回了现金"
        elif cq >= 0.5:
            judge = "一般，有部分利润还挂在账上没收回"
        else:
            judge = "偏低，利润里很多是应收账款，钱还没真正到手，要重点留意"
        add(f"- **净现比 {_num(cq)}**：每赚 1 元账面利润，实际收回 {_num(cq)} 元现金。{judge}。")
    if fcf is not None:
        add(f"- **自由现金流 {_money(fcf)}**：{'经营活动赚的钱，除了维持和扩大生意的投入后还有富余' if fcf > 0 else '经营赚的钱基本都投回生意里了，暂时没有富余，若持续为负需留意'}。")
    cq_grade = next((f"[{s:.0f}/100]" for n, s, _ in eq['parts'] if n == "现金含量"), "")
    add(f"\n> 一句话：{eq['verdict']} {cq_grade}\n")

    # ===== 6. 家底安全 =====
    sections.append("家底与偿债安全")
    add("## 六、家底厚不厚？借钱安不安全？\n")
    dr = _v(row, "debt_ratio")
    cr = _v(row, "current_ratio")
    cash_r = _v(row, "cash_ratio")
    add(f"- **资产负债率 {_pct(dr)}**：{'家底扎实，主要靠自己的钱经营' if dr is not None and dr <= 0.4 else '适度负债，在利用财务杠杆' if dr is not None and dr <= 0.7 else '负债偏高，下滑时偿债压力会放大' if dr is not None else '数据不足'}。")
    add(f"- **流动比率 {_num(cr)}**：{'短期偿债能力充足' if cr is not None and cr >= 1.5 else '短期偿债能力一般' if cr is not None and cr >= 1 else '一年内要还的债比手头流动资金还多，有短期压力' if cr is not None else '数据不足'}。")
    add(f"- **货币资金占总资产 {_pct(cash_r)}**：{'手头现金充裕，抗风险能力强' if cash_r is not None and cash_r >= 0.3 else '现金储备一般' if cash_r is not None else '数据不足'}。")
    add(f"\n**财务风险评分：{risk['score']:.0f}/100（{risk['level']}）**" if risk['score'] is not None else "")
    for name, s, desc in risk['parts']:
        add(f"- {name}（{s:.0f}分，越高越危险）：{desc}")
    add("")

    # ===== 7. 运营效率 =====
    sections.append("运营效率")
    add("## 七、资产用得效率高不高？\n")
    ar_days = _v(row, "receivable_days")
    inv_days = _v(row, "inventory_days")
    cc = _v(row, "cash_cycle")
    at = _v(row, "asset_turnover")
    add(f"- **应收账款 {_num(ar_days, 0)} 天收回**：{'回款很快，客户很守信用' if ar_days is not None and ar_days <= 45 else '回款周期中等' if ar_days is not None and ar_days <= 90 else '回款偏慢，资金被客户占用较多' if ar_days is not None else '数据不足'}。")
    add(f"- **存货 {_num(inv_days, 0)} 天周转一次**：{dims['business_model']['evidence'][1] if len(dims['business_model']['evidence'])>1 and '存货' in dims['business_model']['evidence'][1] else '存货周转情况见商业模式分析'}。")
    if cc is not None:
        add(f"- **现金转换周期 {_num(cc, 0)} 天**：从付钱进货到收回货款的平均时间，越短说明资金周转越快。")
    add(f"- **总资产周转率 {_num(at)}**：{'资产利用效率高，用较少的资产撬动了更多收入' if at is not None and at >= 1 else '资产周转偏慢，属于重资产经营' if at is not None else '数据不足'}。")
    if dup['ok']:
        add(f"\n**ROE 变动归因：**{dup['explanation']}")
        add("\n也就是说，股东回报的变化主要来自：")
        for name, val in dup['contributions']:
            add(f"- {name}：贡献 {val*100:+.2f} 个百分点（{'推高' if val >= 0 else '拉低'} ROE）")
    add("")

    # ===== 8. 竞争力 =====
    sections.append("竞争力护城河")
    add("## 八、这家公司有护城河吗？\n")
    comp = dims['competitiveness']
    add(f"综合竞争力评级：**{comp['level']}**（{comp['score']:.0f}/100）——{comp['verdict']}\n" if comp['score'] is not None
        else f"{comp['verdict']}\n")
    if comp['pillars']:
        rows = [[p['name'], f"{p['score']:.0f}", p['desc']] for p in comp['pillars']]
        add(_md_table(["竞争力维度", "得分", "说明"], rows))
    add("")

    # ===== 9. 同行定位 =====
    sections.append("同行中的位置")
    add("## 九、放到同行里，它排第几？\n")
    if not peer.empty:
        if group_name:
            add(f"该主体属于「{group_name}」同行组，下面是它在同行中的位置：\n")
        rows = []
        for _, r in peer.iterrows():
            rows.append([r['指标'], fmt(r['指标'], r['本主体']) if False else _format_metric(r),
                         r['排名'], r['评价']])
        add(_md_table(["指标", "本主体", "同行排名", "评价"], rows))
        good = peer[peer['评价'].isin(['领先', '偏上'])]
        bad = peer[peer['评价'].isin(['落后', '偏下'])]
        if not good.empty:
            add(f"\n**领先的地方**：{', '.join(good['指标'].tolist())}。")
        if not bad.empty:
            add(f"**落后需要补的地方**：{', '.join(bad['指标'].tolist())}。")
    else:
        add("同行对比需要配置同行组并为同组主体采集数据（当前样本不足）。"
            "配置方法见 `config/peers.yaml`。")
    add("")

    # ===== 10. 财报信号 =====
    sections.append("财报异常信号")
    add("## 十、有没有需要留个心眼的地方？\n")
    man = dims['manipulation']
    add(f"**{man['verdict']}**\n")
    for s in man['signals']:
        add(f"- **[{s['severity']}风险] {s['title']}**：{s['desc']}")
    add("")
    # 季节性
    se = dims['seasonality']
    add("**季节性规律：**\n")
    add(se['narrative'])
    if se['quarters'] and any(q['revenue_share'] is not None for q in se['quarters']):
        rows = [[q['name'], _pct(q['revenue_share']), _pct(q['profit_share'])]
                for q in se['quarters']]
        add("")
        add(_md_table(["季度", "营收占比", "利润占比"], rows))
    add("")

    # ===== 11. 未来看点 =====
    sections.append("未来要盯什么")
    add("## 十一、接下来该盯住什么？\n")
    watch = []
    nm_diff = _v(row, "net_margin__yoy_diff")
    if nm_diff is not None and nm_diff < 0:
        watch.append("**净利率能否止跌回升**：关注毛利率和各项费用率的变化，看成本压力是否缓解。")
    if cq is not None and cq < 1:
        watch.append("**现金回款情况**：净现比偏低，重点看应收账款周转是否改善、经营现金流能否跟上利润。")
    if rec_yoy := _v(row, "receivable_yoy"):
        if rec_yoy > 0.2:
            watch.append("**应收账款增速**：当前增速较快，若持续快于收入，需警惕收入质量。")
    if dr is not None and dr > 0.6:
        watch.append("**负债水平**：负债率偏高，关注利息保障倍数和到期债务的偿还安排。")
    # 模型预测
    for key, title, ismoney in [("forecast_revenue", "营业收入", True), ("forecast_roe", "ROE", False)]:
        f = d[key]
        if f['ok']:
            val = f['forecast'][-1]['value']
            shown = _money(val) if ismoney else _pct(val)
            watch.append(f"**{title}趋势**：近 {len(f['history'])} 年呈{f['direction']}趋势，模型外推下一年约 **{shown}**"
                         f"（R²={f['r2']:.2f}，{'趋势较可靠' if f['reliable'] else '波动较大仅供参考'}）。")
    if not watch:
        watch.append("各项指标相对平稳，建议持续跟踪营收、净利率和经营现金流的变化趋势。")
    for i, w in enumerate(watch, 1):
        add(f"{i}. {w}")
    add("")
    # 长期趋势
    add("**长期趋势一览：**\n")
    for line in trend:
        add(line)
    add("")

    # ===== 12. 现金流解剖 =====
    sections.append("现金流解剖")
    add("## 十二、现金流解剖：利润之外，钱到底怎么流的？\n")
    cf = deep['cash_flow']
    if cf['ok']:
        for line in cf['lines']:
            add(line if line.startswith("\n") else line)
        if cf['score'] is not None:
            add(f"\n> 现金流质量评分：**{cf['score']:.0f}/100**（结合利润含金量、自由现金流和资本开支强度）。")
    else:
        add(cf['lines'][0] if cf['lines'] else "现金流数据不足。")
    add("")

    # ===== 13. 资产质量 =====
    sections.append("资产质量")
    add("## 十三、资产质量：家当实在不实在？\n")
    aq = deep['asset_quality']
    if aq['ok']:
        for line in aq['lines']:
            add(line)
        add("\n> 通俗讲：速动比率看『不卖存货能不能还债』，现金比率看『手头现金够不够还短债』，"
            "应收+存货占比看『多少家当压在客户和仓库里』。")
    else:
        add(aq['lines'][0] if aq['lines'] else "资产明细数据不足。")
    add("")

    # ===== 14. 盈利成色 =====
    sections.append("盈利成色")
    add("## 十四、盈利成色：利润是主业赚的还是别处来的？\n")
    ec = deep['earnings_color']
    if ec['ok']:
        for line in ec['lines']:
            add(line)
        add("\n> 判断利润好不好，不只看赚了多少，更要看是不是主业稳定赚来的、税费是否合理、毛利率是否经得起时间考验。")
    else:
        add(ec['lines'][0] if ec['lines'] else "盈利明细数据不足。")
    add("")

    # ===== 15. 长期复利 =====
    sections.append("长期成长复利")
    add("## 十五、把时间拉长看：长期复利如何？\n")
    gc = deep['growth_compound']
    if gc['ok']:
        for line in gc['lines']:
            add(line)
        add("\n> 复合增速（CAGR）能抹平单年波动，看出一家公司真正的长期成长速度。"
            "利润增速持续快过收入，往往意味着护城河在加深。")
    else:
        add(gc['lines'][0] if gc['lines'] else "长期数据不足。")
    add("")

    # ===== 16. 行动建议 =====
    sections.append("行动建议")
    add("## 十六、接下来该怎么做？——分层行动建议\n")
    add(f"**{advice['headline']}**\n")
    for pri, title in [("P0", "立即处理"), ("P1", "重点关注"), ("P2", "长期优化")]:
        items = advice[pri.lower()]
        add(f"### {pri} · {title}（{len(items)} 项）\n")
        if not items:
            add("暂无。\n")
            continue
        for it in items:
            add(f"**{it['title']}**")
            add(f"- 依据：{it['evidence']}")
            add(f"- 建议动作：{it['action']}")
            add(f"- 观察指标：{it['watch']}")
            add("")
    if advice['watch_signals']:
        add("**未来最该盯住的 5 个信号：**\n")
        for i, w in enumerate(advice['watch_signals'], 1):
            add(f"{i}. {w}")
        add("")
    add("> 建议按 P0 → P1 → P2 的顺序推进：先化解风险，再改善质量，最后追求优化。")

    # ===== 17. 小白总结 =====
    sections.append("给不看财报的人的三句话")
    add("## 十七、给不看财报的人的三句话\n")
    gm = _v(row, "gross_margin")
    roe = _v(row, "roe")
    n = 1
    if gm is not None:
        add(f"{n}. **生意本身**：每卖 100 块钱的货，能留下 {gm*100:.0f} 块毛利，"
            f"这门生意{'挺赚钱' if gm >= 0.3 else '利润空间一般'}。")
        n += 1
    if roe is not None:
        add(f"{n}. **帮股东赚钱**：股东投 100 块，一年能赚回 {roe*100:.0f} 块，"
            f"能力{'不错' if roe >= 0.15 else '一般'}。")
        n += 1
    if cq is not None:
        add(f"{n}. **钱是不是真的**：每赚 1 块账面利润，实际收回 {cq:.2f} 块现金，"
            f"{'是实打实的钱' if cq >= 1 else '含金量还得再看看'}。")
    add("")

    # ===== 18. 投资结论（仅 A股 / 港股） =====
    sections.append("投资结论")
    add(invest_markdown(invest))
    add("---")
    add("*本报告由规则引擎基于财报数据自动生成，所有数字来自数据库计算，仅用于学习研究，不构成投资建议。*")

    markdown = "\n".join(out)

    # 图表数据（供页面渲染）
    charts = {
        "profit_funnel": funnel,
        "competitiveness": comp['pillars'],
        "peer": peer,
        "seasonality": se['quarters'],
        "dupont": dup['contributions'] if dup['ok'] else [],
        "trend": trend,
        "cash_flow": cf,
        "advice_counts": advice['counts'],
    }
    return {"markdown": markdown, "charts": charts, "sections": sections,
            "advice": advice,
            "meta": {"entity": entity_id, "period": period, "total": total,
                     "grade": gtext, "bm": bm['name'], "risk": risk['level'],
                     "invest": invest}}


def _format_metric(r) -> str:
    """同行表里格式化本主体数值（按指标类型）。"""
    v = r.get('本主体')
    if v is None or v != v:
        return "—"
    key_map = {
        "毛利率": "gross_margin", "净利率": "net_margin", "净资产收益率 ROE": "roe",
        "总资产收益率 ROA": "roa", "资产负债率": "debt_ratio",
    }
    key = key_map.get(r.get('指标'), "")
    fmt_type = {"debt_ratio": "percent"}.get(key)
    from ai.plain_report import METRICS_CFG
    fmt_type = METRICS_CFG['metrics'].get(key, {}).get('format', fmt_type)
    if fmt_type == 'percent':
        return _pct(v)
    if fmt_type == 'money':
        return _money(v)
    return _num(v)
