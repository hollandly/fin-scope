"""上市投资结论引擎：把财报体检结果压缩成一句明确的研究结论。

只对 A股 / 港股主体输出「值不值得投资、投资时要注意什么」；
自有财务不进入本引擎，仍走经营建议。

重要边界：只判断「公司质地」，不判断「股价贵贱」。
不接行情和估值数据，因此结论是财报研究结论，不是买卖指令。
"""
import re

import pandas as pd

from metrics.model import earnings_quality, risk_score, growth_quality
from metrics.dimensions import analyze_all
from metrics.business_story import describe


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
    if a >= 1e4: return f"{v/1e4:.0f}万元"
    return f"{v:.0f}元"


def _is_listed(market: str | None, profile: dict | None) -> bool:
    m = str(market or "").strip().lower()
    pm = str((profile or {}).get("market") or "").strip().lower()
    return m in ("a_share", "hk_share") or pm in ("a_share", "hk_share")


def assess(row: pd.Series, history: pd.DataFrame | None = None, *,
           market: str | None = None, profile: dict | None = None,
           signals: dict | None = None) -> dict:
    """生成上市投资研究结论。"""
    profile = profile or {}
    listed = _is_listed(market, profile)
    name = str(profile.get("name") or _v(row, "entity_id") or "这家公司")
    story = describe(profile)

    eq = earnings_quality(row)
    risk = risk_score(row)
    growth = growth_quality(row)
    if signals is None:
        try:
            signals = analyze_all(row, history if history is not None else pd.DataFrame())["manipulation"]
        except Exception:
            signals = {}
    high = int(signals.get("high") or 0)
    sig_count = int(signals.get("count") or 0)

    roe = _v(row, "roe")
    nm = _v(row, "net_margin")
    gm = _v(row, "gross_margin")
    cq = _v(row, "cash_quality")
    fcf = _v(row, "fcf")
    dr = _v(row, "debt_ratio")
    cr = _v(row, "current_ratio")
    rev_yoy = _v(row, "revenue_yoy")
    ni_yoy = _v(row, "net_income_yoy")
    inv_days = _v(row, "inventory_days")
    ar_days = _v(row, "receivable_days")

    # ---- 加权打分：只统计有数据的项，缺失不扣分 ----
    checks = []

    def check(cond: bool | None, weight: int, yes: str, no: str, has: bool = True):
        if not has:
            return
        checks.append({"weight": weight, "pass": bool(cond), "yes": yes, "no": no})

    check((eq.get("score") or 0) >= 60, 18,
          f"盈利质量得分 {eq['score']:.0f}/100，赚钱成色不错" if eq.get("score") is not None else "",
          f"盈利质量得分 {eq['score']:.0f}/100，赚钱成色一般" if eq.get("score") is not None else "",
          eq.get("score") is not None)
    check((risk.get("score") or 100) <= 40, 18,
          f"财务风险 {risk['score']:.0f}/100，家底相对安全" if risk.get("score") is not None else "",
          f"财务风险 {risk['score']:.0f}/100，家底有压力" if risk.get("score") is not None else "",
          risk.get("score") is not None)
    check(roe is not None and roe >= 0.10, 12,
          f"100 块本钱一年能挣回 {_pct(roe)}" if roe is not None else "",
          f"100 块本钱一年只挣回 {_pct(roe)}" if roe is not None else "",
          roe is not None)
    check(nm is not None and nm >= 0.05, 8,
          f"每收 100 块最终剩 {_pct(nm)}" if nm is not None else "",
          f"每收 100 块最终只剩 {_pct(nm)}" if nm is not None else "",
          nm is not None)
    check(cq is not None and cq >= 1.0, 14,
          f"账上每赚 1 块，兜里收回 {_num(cq)} 块" if cq is not None else "",
          f"账上每赚 1 块，兜里只收回 {_num(cq)} 块" if cq is not None else "",
          cq is not None)
    check(fcf is not None and fcf > 0, 8,
          f"添完家当还剩 {_money(fcf)} 余钱" if fcf is not None else "",
          f"添完家当还差 {_money(abs(fcf))}" if fcf is not None else "",
          fcf is not None)
    check(growth.get("level") in ("优秀", "良好"), 12,
          growth.get("verdict", ""), growth.get("verdict", ""), bool(growth.get("ok")))
    check(dr is not None and dr <= 0.60, 6,
          f"借来的钱占家当 {_pct(dr)}，不算高" if dr is not None else "",
          f"借来的钱占家当 {_pct(dr)}，偏高" if dr is not None else "",
          dr is not None)
    check(high == 0, 4,
          "没发现高风险财报信号",
          f"发现 {high} 个高风险财报信号" if high else f"发现 {sig_count} 个财报信号，需留意",
          True)

    total_w = sum(c["weight"] for c in checks)
    got_w = sum(c["weight"] for c in checks if c["pass"])
    score = got_w / total_w * 100 if total_w else None

    positives = [c["yes"] for c in checks if c["pass"] and c["yes"]]
    negatives = [c["no"] for c in checks if not c["pass"] and c["no"]]

    # ---- 明确结论 ----
    if score is None:
        short, headline, tone = "数据不足", "关键财务数据不够，暂时不能给出投资结论。", "warn"
    elif score >= 75:
        short = "值得投资"
        headline = f"{name}财报质地优秀，值得放进真金白银的候选名单。"
        tone = "good"
    elif score >= 55:
        short = "可以观察"
        headline = f"{name}财报质地尚可，但还有条件，先放自选观察更稳妥。"
        tone = "info"
    else:
        short = "暂不建议"
        headline = f"{name}财报质地有明显短板，现阶段不建议投钱进去。"
        tone = "warn"

    # ---- 投资时要注意什么 ----
    cautions = []
    if cq is not None and cq < 1:
        cautions.append(f"**钱收得回来吗**：账上每赚 1 块只收回 {_num(cq)} 块，先把欠款和存货盯紧。")
    if fcf is not None and fcf <= 0:
        cautions.append(f"**余钱够不够**：添完家当后还差 {_money(abs(fcf))}，分红和还债能力会受限。")
    if dr is not None and dr > 0.5:
        cautions.append(f"**欠债压力**：每 100 块家当里借来 {_pct(dr)}，利率或行情一变就难受。")
    if cr is not None and cr < 1.2:
        cautions.append(f"**短期还钱能力**：流动资金只够盖短债 {_num(cr)} 倍，现金流要盯紧。")
    if growth.get("ok") and growth.get("level") in ("警惕", "危险"):
        cautions.append(f"**成长成色**：{growth['verdict']}。")
    if gm_diff := _v(row, "gross_margin__yoy_diff"):
        if gm_diff < -0.03:
            cautions.append(f"**差价变薄**：每 100 块比去年同期少赚 {abs(gm_diff)*100:.0f} 块，看看是降价还是成本涨。")
    if inv_days is not None and inv_days > 180:
        cautions.append(f"**货压得久**：仓库里的货平均 {inv_days:.0f} 天才卖完一遍。{story['inventory_warn']}")
    if ar_days is not None and ar_days > 90:
        cautions.append(f"**欠款收得慢**：卖完货平均 {ar_days:.0f} 天才收回钱，钱老在外头飘。")
    if high:
        cautions.append(f"**财报信号**：发现 {high} 个高风险信号，先把来源查清楚再谈投资。")
    if not cautions:
        cautions.append("**没有明显硬伤**：但财报只讲过去，买点还要看股价贵不贵。")

    cautions.append("**只看了财报，没看股价**：这里不判断估值贵贱，买入时机要看价格、行业周期和您自己的仓位。")

    watch = []
    if cq is not None and cq < 1.2: watch.append("每个季度钱有没有真的收回来")
    if roe is not None: watch.append("本钱生钱的本事能不能守住")
    if rev_yoy is not None or ni_yoy is not None: watch.append("营收和利润是不是还在同步长")
    if dr is not None and dr > 0.4: watch.append("欠账有没有继续变多")
    watch.append("同行比较有没有掉队")

    plain_cautions = [re.sub(r"\*\*(.+?)\*\*", r"\1", c) for c in cautions[:2]]

    return {
        "listed": listed,
        "market": market or profile.get("market") or "",
        "name": name,
        "score": score,
        "short": short,
        "headline": headline,
        "tone": tone,
        "positives": positives[:4],
        "negatives": negatives[:4],
        "cautions": cautions[:6],
        "plain_cautions": plain_cautions,
        "watch": watch[:4],
        "price_note": "本结论只回答「公司质地值不值得研究」，不回答「现在这个股价贵不贵」。",
        "grandpa": (
            f"爷爷，我把话挑明：**{short}**。{headline}"
            + ("挣的是真钱、欠账也不多，您要是动心，仍得看价钱合不合适。"
               if score is not None and score >= 75 else
               "先放一边看着，别急着掏钱，等它把短板补上再说。"
               if score is not None and score < 55 else
               "能做，但得盯着几个条件，不能光凭这份账本就下手。")
            + f"投资时要留意：{'；'.join(plain_cautions)}。"
            + f"往后就盯住：{'、'.join(watch[:3])}。记住，这里没算股价贵不贵。"
        ),
    }


def to_markdown(v: dict) -> str:
    """把结论渲染成 Markdown 章节。"""
    if not v.get("listed"):
        return "## 十八、投资结论\n\n主体为自有财务，不适用上市投资结论；请看第十六节的经营建议。\n"
    lines = [
        "## 十八、投资结论：值不值得投资？\n",
        f"**明确结论：{v['short']}。** {v['headline']}\n",
        f"财报质地打分 **{v['score']:.0f}/100**（满分 100，只看财报，不看股价）。" if v.get("score") is not None else "关键财务数据不足，无法打分。",
        "",
        "> " + v["price_note"] + "\n",
    ]
    if v["positives"]:
        lines.append("**支撑这个结论的地方：**\n")
        lines += [f"- {x}" for x in v["positives"]]
        lines.append("")
    if v["negatives"]:
        lines.append("**拖后腿的地方：**\n")
        lines += [f"- {x}" for x in v["negatives"]]
        lines.append("")
    lines.append("**真要投资，要盯住这几样：**\n")
    lines += [f"{i}. {x}" for i, x in enumerate(v["cautions"], 1)]
    lines.append("")
    lines.append("**往后跟踪信号：**" + "；".join(v["watch"]) + "。\n")
    return "\n".join(lines)
