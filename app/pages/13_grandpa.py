"""说给爷爷听：零财务术语的图解卡片版。大字高亮数字 + 生活化图标 + 结论色块，
正常字号，与系统 UI 风格统一。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import streamlit as st

from theme import (brand, inject_css_v2, story_card, num_tiles, story_tip, verdict,
                   ACCENT, TEAL, AMBER, UP, DOWN, MUTED)
from storage.db import init_db, read_facts, read_profile
from metrics.engine import build_wide, add_yoy, compute
from metrics.business_story import describe
from metrics.investment_verdict import assess
from ai.grandpa_report import build_grandpa_report
from ai.export_report import to_docx, to_html

init_db()
inject_css_v2()
brand()

st.header("说给爷爷听")
st.caption("一个财务词儿都不用 · 图解卡片版 · 听完就能拿主意")


def _v(row, key):
    v = row.get(key) if hasattr(row, "get") else None
    return v if v is not None and v == v else None


def _pct(v, d=0):
    return f"{v*100:.{d}f}" if v is not None else "—"


def _money(v):
    if v is None: return "—"
    a = abs(v)
    if a >= 1e8: return f"{v/1e8:.1f}亿"
    if a >= 1e4: return f"{v/1e4:.0f}万"
    return f"{v:.0f}"


facts = read_facts()
if facts.empty:
    st.info("账本还是空的，先去「数据管理」抓点数据来。")
    st.stop()

wide = compute(add_yoy(build_wide(facts)))
c1, c2 = st.columns([2, 1])
with c1:
    entity = st.selectbox("看哪家", sorted(wide["entity_id"].unique()), key="gp_entity")
with c2:
    sub = wide[wide["entity_id"] == entity].sort_values("period")
    period = st.selectbox("哪一期", list(reversed(sub["period"].tolist())), key="gp_period")

row = sub[sub["period"] == period].iloc[0]
profile = read_profile(entity) or {}
story = describe(profile)
company_name = str(profile.get("name") or entity)
goods, kind = story["goods"], story["kind"]
invest = assess(row, sub, market=profile.get("market"), profile=profile)
rep = build_grandpa_report(company_name, period, row, sub, story=story, invest=invest)
md = rep["markdown"]

# 取数
rev, ni = _v(row, "revenue"), _v(row, "net_income")
gm, nm, roe = _v(row, "gross_margin"), _v(row, "net_margin"), _v(row, "roe")
cq, dr, cr = _v(row, "cash_quality"), _v(row, "debt_ratio"), _v(row, "current_ratio")
cfo, capex, fcf = _v(row, "operating_cash_flow"), _v(row, "capex"), _v(row, "fcf")
ar = _v(row, "accounts_receivable")
ar_days, inv_days = _v(row, "receivable_days"), _v(row, "inventory_days")
rev_yoy, ni_yoy, gm_diff = _v(row, "revenue_yoy"), _v(row, "net_income_yoy"), _v(row, "gross_margin__yoy_diff")
sell, rd = _v(row, "selling_expense_ratio"), _v(row, "rd_expense_ratio")

# ===== 开场卡：先说清这家是干什么的 =====
story_card("👴", f"爷爷，坐下来听我说说{company_name}",
           f"{period} 的账本 · {story['shop']}",
           f"先跟您交代清楚：这是 **{story['shop']}**。{story['plain']}"
           "您就当我是村头那个念过几年书的孙子，把这家当成一户人家，一桩一桩念给您听。")

# ===== 1. 一句话交底 =====
score = rep["meta"]["score"]
if roe is not None and roe >= 0.15 and cq is not None and cq >= 1 and (dr is None or dr <= 0.5):
    lead1, tone1 = "日子过得挺滋润", "good"
elif (roe is not None and roe < 0.08) or (cq is not None and cq < 0.6):
    lead1, tone1 = "日子过得有点紧巴", "warn"
else:
    lead1, tone1 = "日子过得还算安稳", "info"

num_tiles([
    {"icon": "💰", "value": _money(rev), "label": story["money"], "color": ACCENT},
    {"icon": "🪙", "value": _money(ni), "label": "最后落袋的钱", "color": TEAL},
    {"icon": "🎯", "value": _pct(roe) + "%", "label": "100块本钱挣回多少", "color": AMBER},
])
verdict(f"**一句话交底**：{company_name}这户**{lead1}**人家——"
        + ("能挣钱、挣的是真钱、手里还不缺钱，您基本可以放心。"
           if tone1 == "good" else
           "要么挣钱费劲，要么挣的钱没真正拿到手，您得多留个心眼。"
           if tone1 == "warn" else
           "不算特别风光，但也没啥大毛病，稳稳当当。"), tone1)

# ===== 2. 靠啥挣钱 =====
if gm is not None:
    if gm >= 0.5: margin_note = "这生意利润厚，说明它有独门手艺或者名气大。"
    elif gm >= 0.25: margin_note = "这门生意挣的是个中等差价，不算暴利，但踏踏实实。"
    else: margin_note = "这门生意挣的差价薄，全靠走得快、卖得多。"
    story_card("🏪", f"{company_name}靠啥挣钱？", f"卖100块{goods}，剩多少是自己的",
               f"这是{kind}。{story['plain']}它卖 100 块钱的{goods}，"
               f"光成本就花掉 **{100-gm*100:.0f} 块**，剩下 **{gm*100:.0f} 块**是它自己的。{margin_note}")
    num_tiles([
        {"icon": "🏷️", "value": _pct(gm) + "%", "label": "卖100块剩多少", "color": TEAL if gm>=0.3 else AMBER},
        *([{"icon": "📣", "value": _pct(sell) + "%", "label": "每100块花在招揽客人", "color": ACCENT}] if sell is not None else []),
        *([{"icon": "🔧", "value": _pct(rd) + "%", "label": "每100块花在琢磨新东西", "color": "#8B5CF6"}] if rd is not None else []),
    ])
    story_tip(f"要比较，就拿{story['peers']}比——同一个行当的买卖，才有可比性。")

# ===== 3. 挣多少剩多少 =====
story_card("🧾", "一年下来，挣了多少、兜里剩多少？", f"{story['money']} vs 真正落袋",
           f"这是{kind}的账：把成本、伙计工钱、水电房租、税，该扣的全扣掉，才是真正落袋的钱。")
num_tiles([
    {"icon": "📦", "value": _money(rev), "label": story["money"], "color": ACCENT},
    {"icon": "🪙", "value": _money(ni), "label": "扣掉所有开销后落袋", "color": TEAL},
    {"icon": "📊", "value": _pct(nm,1) + "%", "label": "每收100块最终剩多少", "color": AMBER},
])
if rev_yoy is not None and ni_yoy is not None:
    if rev_yoy > 0 and ni_yoy > 0:
        story_tip(f"跟去年比，生意做大了 **{_pct(rev_yoy)}%**，落袋的钱也多了 **{_pct(ni_yoy)}%**——买卖越做越旺。")
    elif rev_yoy > 0 and ni_yoy < 0:
        nd = _pct(abs(ni_yoy),1); nd = nd+"%" if float(nd)>=0.1 else "一丁点"
        story_tip(f"跟去年比，生意做大了（**+{_pct(rev_yoy)}%**），可落袋的钱反倒少了 **{nd}**——摊子铺大了，开销涨得比卖货还快。")
    elif rev_yoy < 0 and ni_yoy < 0:
        story_tip(f"跟去年比，生意少了 **{_pct(abs(rev_yoy))}%**，钱也少挣了 **{_pct(abs(ni_yoy))}%**，买卖有点收缩。")

# ===== 4. 真钱还是白条 =====
story_card("💵", "赚的是真钱，还是一张白条？", "账上赚的不算，兜里进钱才算",
           f"这一条最要紧。对{kind}来说，{story['receivable']}"
           "打个比方：账上每记着赚 1 块钱，兜里实际收回多少？")
num_tiles([
    {"icon": "💰", "value": _money(cfo), "label": "光做买卖净流进的现钱", "color": TEAL},
    {"icon": "🏗️", "value": _money(capex), "label": "添置家当花的钱", "color": AMBER},
    {"icon": "🪣", "value": _money(fcf), "label": "扣完投入能剩的余钱", "color": ACCENT},
])
if cq is not None:
    if cq >= 1.2: cash_tip = "赚的钱不光全收回，还把往年欠款要回来一些——**这钱是实打实的，您放心。**"
    elif cq >= 0.8: cash_tip = "赚的钱基本都收回来了，**还算实在。**"
    elif cq >= 0.5: cash_tip = "有一部分钱还挂在别人账上，**得催催账了。**"
    else: cash_tip = "账上写着赚钱，可真金白银没进来几个——钱都压在欠条和存货里，**这个您得上手心。**"
    story_tip(f"账上每赚 1 块，兜里收回 **{cq:.2f} 块**。{cash_tip}")
if capex is not None:
    story_tip(f"它花出去添家当的钱，对{kind}来说是这么回事：{story['capex']}")

# ===== 5. 家底和欠账 =====
story_card("🏠", "家底厚不厚？外头欠账多不多？", "借来的 vs 自己攒的",
           "看一户人家踏不踏实，就看家当里有多少是借来的、短期还不还得起。")
num_tiles([
    {"icon": "🏦", "value": _pct(dr) + "%", "label": "每100块家当里借来的", "color": UP if (dr or 0)>0.6 else TEAL},
    {"icon": "⏱️", "value": f"{cr:.1f}倍" if cr is not None else "—", "label": "流动资金够还短债几倍", "color": TEAL if (cr or 0)>=1.5 else AMBER},
    {"icon": "🎯", "value": _pct(roe) + "%", "label": "掏100块本钱一年挣回", "color": ACCENT},
])
if roe is not None:
    rt = "这本事很了不得，本钱能生钱的好买卖。" if roe>=0.2 else "这本事不错，钱搁它手里能生钱。" if roe>=0.1 else "这本事一般，生钱慢。"
    story_tip(f"您掏 100 块给它当本钱，一年能挣回 **{roe*100:.0f} 块**。{rt}")

# ===== 6. 货和欠条 =====
story_card("📦", "货压得多不多？欠账要得回来吗？", "仓库和欠条，管家要常盯",
           f"对{kind}来说，{story['inventory']}东西好不好卖、钱收不收得回，是买卖人的本分。")
num_tiles([
    {"icon": "🗃️", "value": f"{inv_days:.0f}天" if inv_days is not None else "—", "label": "仓库的货多久卖完一遍", "color": AMBER if (inv_days or 0)>180 else TEAL},
    {"icon": "🧾", "value": f"{ar_days:.0f}天" if ar_days is not None else "—", "label": "卖完货多久收回钱", "color": AMBER if (ar_days or 0)>90 else TEAL},
    {"icon": "📄", "value": _money(ar), "label": "外头还欠着没还的", "color": ACCENT},
])
if (inv_days is not None and inv_days > 180) or (ar_days is not None and ar_days > 90):
    story_tip(f"这行当的规矩：{story['inventory_warn']}")

# ===== 7. 要留神的地方 =====
warn = []
if cq is not None and cq < 0.7: warn.append("**赚的钱没全拿到手**——账上好看，兜里钱少，得催账。")
if rev_yoy is not None and ni_yoy is not None and rev_yoy>0 and ni_yoy<0: warn.append("**买卖大了钱反倒少挣**——开销涨太猛，得查钱花哪了。")
if gm_diff is not None and gm_diff < -0.03: warn.append(f"**卖货差价变薄了**——每100块比去年少赚 {abs(gm_diff)*100:.0f} 块。")
if dr is not None and dr > 0.7: warn.append("**欠的外债偏多**——年景不好时还债压力大。")
if inv_days is not None and inv_days > 365: warn.append(f"**货压得太久**——{story['inventory_warn']}")
if ar_days is not None and ar_days > 120: warn.append("**欠款收得慢**——钱老在外头飘，手里就紧。")
story_card("⚠️", "有没有啥要留个心眼的？", "我把账本翻了一遍",
           "；".join(warn) if warn else "**没看出啥特别不对劲的地方**——该收的钱收回来了，欠账也在合理范围，货也没烂在库里。")
if warn:
    verdict("要留神的地方：" + "；".join(warn), "warn")
else:
    story_tip(f"往后多留意：**{story['watch']}**——对{kind}来说，这是本分。")

# ===== 8. 交个底 =====
attitude = rep["meta"]["attitude"]
if score is not None and score >= 70: tone8, follow = "good", "您不用天天惦记，隔个一年半载看回账本就行。"
elif score is not None and score >= 50: tone8, follow = "info", "您可以放心，不过下面几样还是留个心。"
else: tone8, follow = "warn", "别急着往里贴钱，先看它能不能缓过来。"

watch = []
if cq is not None and cq < 1: watch.append("**钱能不能收回来**——账上赚的多不算，兜里进钱才算真本事。")
if rev_yoy is not None and ni_yoy is not None and rev_yoy>0 and ni_yoy<0: watch.append("**开销别涨太猛**——买卖大了，钱得跟着多剩。")
if dr is not None and dr > 0.5: watch.append("**欠账别越滚越多**——借钱多了，年景一变就难受。")
watch.append(f"**{story['watch']}**——对{kind}来说，稳住就没事。")
story_card("🤝", "最后，给爷爷交个底", "往后盯住这几样就够了",
           "；".join(f"{i}. {w}" for i, w in enumerate(watch[:5], 1)))
verdict(attitude + " " + follow, tone8)

# ===== 9. 投资结论（仅 A股 / 港股） =====
if invest["listed"]:
    story_card("💹", f"{company_name}到底值不值得投资？", f"明确结论：{invest['short']}",
               invest["grandpa"], color=TEAL if invest["tone"] == "good" else AMBER)
    verdict(f"**投资结论：{invest['short']}**——{invest['headline']} {invest['price_note']}",
            invest["tone"])
    st.markdown("**真要投钱，先盯住这几样：**")
    for c in invest["plain_cautions"]:
        story_tip(c)
else:
    st.info("当前主体是自有财务，不做上市投资结论；这部分请看「财务分析」的经营建议。")

st.markdown("")
st.divider()

# ===== 导出 =====
st.subheader("把这份念叨带走")
e1, e2, e3 = st.columns(3)
with e1:
    st.download_button("📄 大字 Word", data=to_docx(md, f"{entity}_{period}_说给爷爷听"),
                       file_name=f"{entity}_{period}_说给爷爷听.docx",
                       mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                       use_container_width=True)
with e2:
    st.download_button("🌐 打印版（存PDF）", data=to_html(md, f"{entity}_{period}_说给爷爷听").encode("utf-8"),
                       file_name=f"{entity}_{period}_说给爷爷听.html",
                       mime="text/html", use_container_width=True)
with e3:
    st.download_button("📝 纯文字", data=md.encode("utf-8"),
                       file_name=f"{entity}_{period}_说给爷爷听.md",
                       mime="text/markdown", use_container_width=True)
st.caption("这解读是照着账本上的数说的，图的明白，不做买卖的主意。")
