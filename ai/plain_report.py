"""白话财报体检报告：把指标翻译成普通人能看懂的详细诊断。
规则驱动，数字 100% 来自数据库，不依赖 AI。
"""
import pandas as pd
from pipeline.normalize import load_yaml

DICT = load_yaml("plain_explain.yaml")["dictionary"]
METRICS_CFG = load_yaml("metrics.yaml")

DIMENSIONS = {
    "盈利能力": ["gross_margin", "net_margin", "roe", "roa"],
    "偿债能力": ["current_ratio", "debt_ratio", "interest_coverage"],
    "营运能力": ["asset_turnover", "receivable_turnover", "inventory_turnover"],
    "成长能力": ["revenue_yoy", "net_income_yoy"],
    "现金流": ["cash_quality", "fcf"],
}


def rate(key: str, value) -> tuple[str, str]:
    """返回 (评级文字, 评级符号)。"""
    if value is None or (isinstance(value, float) and value != value):
        return "数据不足", "?"
    d = DICT.get(key, {})
    lo, mid, hi = d.get("thresholds", [0, 1, 2])
    if d.get("good_when") == "low":
        if value <= lo: return "优秀", "★★★★★"
        if value <= mid: return "良好", "★★★★"
        if value <= hi: return "一般", "★★★"
        return "偏弱", "★★"
    # high / moderate 都按越高越好（moderate 在词典里用阈值区分）
    if value >= hi: return "优秀", "★★★★★"
    if value >= mid: return "良好", "★★★★"
    if value >= lo: return "一般", "★★★"
    return "偏弱", "★★"


def fmt(key: str, value) -> str:
    if value is None or (isinstance(value, float) and value != value):
        return "—"
    f = METRICS_CFG["metrics"].get(key, {}).get("format", "ratio")
    if f == "percent":
        return f"{value*100:.1f}%"
    if f == "money":
        if abs(value) >= 1e8: return f"{value/1e8:.2f}亿元"
        if abs(value) >= 1e4: return f"{value/1e4:.2f}万元"
        return f"{value:.0f}元"
    return f"{value:.2f}"


def delta_text(key: str, row: pd.Series) -> str:
    d = row.get(f"{key}__yoy_diff")
    if d is None or (isinstance(d, float) and d != d):
        return ""
    f = METRICS_CFG["metrics"].get(key, {}).get("format", "ratio")
    s = f"{d*100:+.1f}个百分点" if f == "percent" else f"{d:+.2f}"
    arrow = "↑" if d > 0 else "↓" if d < 0 else "→"
    return f"比去年同期 {arrow} {s}"


def explain_metric(key: str, row: pd.Series) -> str:
    d = DICT.get(key)
    if not d:
        return ""
    val = row.get(key)
    grade, stars = rate(key, val)
    lines = []
    lines.append(f"**{d['plain']}：{fmt(key, val)}**　`{grade} {stars}`")
    lines.append(f"- 它在问什么：{d['ask']}")
    dt = delta_text(key, row)
    if dt:
        lines.append(f"- 和去年比：{dt}")
    advice = d.get("advice_good") if grade in ("优秀", "良好") else d.get("advice_bad")
    if advice:
        lines.append(f"- 这说明：{advice}")
    lines.append(f"- 打个比方：{d['analogy']}")
    return "\n".join(lines)


def overall_summary(row: pd.Series, scores: dict, total: float) -> str:
    """一句话总结。"""
    dim_names = set(DIMENSIONS.keys())
    valid = {k: v for k, v in scores.items() if k in dim_names and v is not None and v == v}
    if not valid:
        return "数据不足，暂时无法给出整体判断。"
    best = max(valid, key=valid.get)
    worst = min(valid, key=valid.get)
    if total >= 80:
        head = "这是一份相当健康的财报。"
    elif total >= 65:
        head = "整体还算健康，有几个地方值得留意。"
    elif total >= 50:
        head = "这家公司的财务状况一般，有明显需要关注的地方。"
    else:
        head = "这份财报反映出一些比较大的压力，需要仔细阅读下面的分析。"
    return f"{head}综合得分 **{total:.0f} 分**（满分 100）。其中 **{best}** 表现最好，**{worst}** 是最需要关注的一环。"


def anomaly_section(row: pd.Series, flags: dict) -> str:
    """把异常规则翻译成人话。"""
    lines = []
    mapping = {
        "cash_profit_divergence": ("赚的钱没收回来", "账面上有利润，但真正收回来的现金偏少。就像你做了生意、开了发票，客户却还没打钱。要看看应收账款是不是变多了。"),
        "receivable_faster_than_revenue": ("客户欠款增长快过收入", "收入增长的同时，客户欠的钱涨得更快。说明公司可能在用更宽松的赊账条件换增长，回款质量下降。"),
        "high_leverage": ("借的钱偏多", "负债率超过 70%，公司相当一部分家当是借来的。生意好的时候能放大收益，一旦下滑还债压力会明显增加。"),
        "margin_drop": ("毛利率在下滑", "卖同样东西赚的差价变薄了。可能是原材料涨价、产品降价，或者竞争加剧。"),
    }
    for aid, (title, desc) in mapping.items():
        if row.get(aid) == True:
            lines.append(f"- ⚠️ **{title}**：{desc}")
    return "\n".join(lines) or "- 本次未发现明显的异常信号。"


def build_report(entity_id: str, period: str, row: pd.Series, scores: dict, anomaly_flags: dict) -> str:
    """生成完整白话体检报告（Markdown）。"""
    total = scores.get("总分")
    out = []
    out.append(f"# {entity_id} · 财报体检报告")
    out.append(f"**报告期：{period}**\n")

    # 一句话结论
    out.append("## 一句话说清")
    out.append(overall_summary(row, scores, total) if total is not None and total == total else "数据不足，无法给出整体判断。")
    out.append("")

    # 六维度详解
    for dim, keys in DIMENSIONS.items():
        out.append(f"## {dim}")
        score = scores.get(dim)
        if score is not None and score == score:
            out.append(f"> 这一块得分：**{score:.0f}/100**")
        out.append("")
        for k in keys:
            if k not in row.index:
                continue
            txt = explain_metric(k, row)
            if txt:
                out.append(txt)
                out.append("")

    # 风险提示
    out.append("## 需要警惕的信号")
    out.append(anomaly_section(row, anomaly_flags))
    out.append("")

    # 给小白的总结
    out.append("## 给不看财报的人的三句话")
    points = []
    gm = row.get("gross_margin")
    if gm is not None and gm == gm:
        points.append(f"1. 这门生意本身{'挺赚钱' if gm >= 0.3 else '利润空间一般'}——每卖 100 块能留下 {gm*100:.0f} 块毛利。")
    roe = row.get("roe")
    if roe is not None and roe == roe:
        points.append(f"2. 帮股东赚钱的能力{'不错' if roe >= 0.15 else '一般'}——股东投 100 块，一年赚回 {roe*100:.0f} 块。")
    cq = row.get("cash_quality")
    if cq is not None and cq == cq:
        points.append(f"3. 利润{'是真金白银' if cq >= 1 else '含金量有待提高'}——每赚 1 块账面利润，实际收回 {cq:.2f} 块现金。")
    out.extend(points or ["1. 数据不足，无法生成通俗总结。"])
    out.append("")
    out.append("---")
    out.append("*本报告由规则引擎基于公开/自有财务数据自动生成，仅用于学习研究，不构成投资建议。*")

    return "\n".join(out)
