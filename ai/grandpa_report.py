"""老爷爷版解读：一个财务术语都不用，全用开铺子、种地、过日子的道理讲清楚。

原则：
1. 不出现"净现比/ROE/毛利率/资产负债率"这类词，先说人话，数字放括号里。
2. 每个结论都配一个生活场景的比方。
3. 末尾必须有明确的"交个底"——好不好、该不该放心、往后盯哪几样。
纯规则驱动，数字来自数据库。
"""
import pandas as pd

from metrics.business_story import describe


def _v(row, key):
    if row is None:
        return None
    v = row.get(key) if hasattr(row, "get") else None
    return v if v is not None and v == v else None


def _pct(v, d=0):
    return f"{v*100:.{d}f}" if v is not None else "—"


def _num(v, d=2):
    return f"{v:.{d}f}" if v is not None else "—"


def _money(v):
    """口语化的钱数。"""
    if v is None:
        return "没查到"
    a = abs(v)
    if a >= 1e8: return f"{v/1e8:.1f} 亿元"
    if a >= 1e4: return f"{v/1e4:.0f} 万元"
    return f"{v:.0f} 元"


def _annual(history):
    if history is None or history.empty:
        return pd.DataFrame()
    a = history[history["period"].str.endswith("12-31")].sort_values("period")
    return a if not a.empty else history.sort_values("period")


def build_grandpa_report(entity, period, row, history, story=None, invest=None) -> dict:
    """生成一份老爷爷也能听懂的解读。story 为企业画像，invest 为上市投资结论。"""
    out = []
    add = out.append
    sections = []
    story = story or describe({"name": entity})
    goods, kind = story["goods"], story["kind"]

    # 关键数（先取好，后面反复用）
    rev = _v(row, "revenue")
    ni = _v(row, "net_income")
    gm = _v(row, "gross_margin")
    nm = _v(row, "net_margin")
    roe = _v(row, "roe")
    cq = _v(row, "cash_quality")
    dr = _v(row, "debt_ratio")
    cr = _v(row, "current_ratio")
    sell = _v(row, "selling_expense_ratio")
    rd = _v(row, "rd_expense_ratio")
    fcf = _v(row, "fcf")
    cfo = _v(row, "operating_cash_flow")
    capex = _v(row, "capex")
    ar = _v(row, "accounts_receivable")
    inv = _v(row, "inventory")
    ar_days = _v(row, "receivable_days")
    inv_days = _v(row, "inventory_days")
    rev_yoy = _v(row, "revenue_yoy")
    ni_yoy = _v(row, "net_income_yoy")
    gm_diff = _v(row, "gross_margin__yoy_diff")

    # ============ 开场 ============
    add(f"# 说给爷爷听的大白话：{entity} 这家公司")
    add("")
    add(f"先跟您交代清楚：这是 **{story['shop']}**。{story['plain']}")
    add("")
    add(f"爷爷，我把 {period} 这期的账本翻来覆去看了几遍，现在用咱们过日子的说法，"
        "一桩一桩讲给您听。您就当我是村头那个念过几年书的孙子，坐您旁边给您念叨。")
    add("")

    # ============ 一、一句话交底 ============
    sections.append("一句话交底")
    add("## 一、先交个底：这家公司到底咋样？\n")
    # 总体判断：用"这户人家过日子"作結论
    if roe is not None and roe >= 0.15 and cq is not None and cq >= 1 and (dr is None or dr <= 0.5):
        bottom = "说得直白点：**这是一户日子过得挺滋润的人家**——能挣钱、挣的是真钱、手里还不缺钱，爷爷您基本可以放心。"
    elif roe is not None and roe < 0.08 or (cq is not None and cq < 0.6):
        bottom = "说得直白点：**这户人家日子过得有点紧巴**——要么挣钱费劲，要么挣的钱没真正拿到手，爷爷您得多留个心眼。"
    else:
        bottom = "说得直白点：**这是一户日子过得还算安稳的人家**——不算特别风光，但也没啥大毛病，稳稳当当。"
    add(bottom)
    add("")
    add("往下我一样一样说给您听，都是大白话，没有那些绕人的词儿。")
    add("")

    # ============ 二、靠啥挣钱 ============
    sections.append("靠啥挣钱")
    add("## 二、这家是靠啥挣钱的？\n")
    if gm is not None:
        if gm >= 0.5:
            margin_note = "这生意利润厚，说明它有独门手艺或者名气大。"
        elif gm >= 0.25:
            margin_note = "这门生意挣的是个中等差价，不算暴利，但踏踏实实。"
        else:
            margin_note = "这门生意挣的差价薄，全靠量大、走得快。"
        add(f"这是{kind}。{story['plain']}它卖 100 块钱的{goods}，"
            f"光成本就花掉 {100-gm*100:.0f} 块，剩下 **{gm*100:.0f} 块**是它自己的。{margin_note}")
        add(f"要比较，就拿{story['peers']}比——同一个行当的买卖，才有可比性。")
    if sell is not None and sell >= 0.1:
        add(f"它一年还花 **{_pct(sell,0)} 块**（每 100 块收入里）在招揽客人上——就像铺子门口发传单、打广告，"
            "肯花这个钱，说明生意靠的是名气和人头熟。")
    if rd is not None and rd >= 0.08:
        add(f"它还舍得花 **{_pct(rd,0)} 块**（每 100 块收入里）琢磨新东西——就像老匠人一边干活一边琢磨新手艺，"
            "眼下是多花了钱，可往后说不定就靠这个吃饭。")
    if not any([gm is not None, sell is not None, rd is not None]):
        add("这块账本上记得不全，我暂时没法跟您说清楚它靠啥挣钱。")
    add("")

    # ============ 三、挣了多少、剩多少 ============
    sections.append("挣了多少剩多少")
    add("## 三、一年下来，挣了多少、兜里剩多少？\n")
    if rev is not None:
        add(f"这一期{story['money']}一共是 **{_money(rev)}**。这是毛收入，还没扣开销呢。")
    if ni is not None and rev is not None and rev != 0:
        left = _pct(ni/rev, 1) if nm is None else _pct(nm, 1)
        add(f"把进货钱、伙计工钱、水电房租、税，该扣的全扣掉，最后真正落袋 **{_money(ni)}**——"
            f"每收 100 块，到最后剩 **{left} 块**是自己家的。")
    if nm is not None:
        if nm >= 0.15:
            add("这剩头的比例不算低，说明这铺子会过日子，花钱有数。")
        elif nm >= 0.05:
            add("剩头一般般，挣的多、花的也不少。")
        else:
            add("剩头有点薄，挣的钱大半都花出去了，得看花得值不值。")
    if rev_yoy is not None and ni_yoy is not None:
        if rev_yoy > 0 and ni_yoy > 0:
            add(f"跟去年同期比，生意做大了 **{_pct(rev_yoy,0)}%**，落袋的钱也多了 **{_pct(ni_yoy,0)}%**，"
                "这是好事——买卖越做越旺。")
        elif rev_yoy > 0 and ni_yoy < 0:
            ni_drop = _pct(abs(ni_yoy), 1)
            ni_drop = f"{ni_drop}%" if float(ni_drop) >= 0.1 else "一丁点"
            add(f"跟去年同期比，生意是做大了（多卖了 **{_pct(rev_yoy,0)}%**），"
                f"可落袋的钱反倒少了 **{ni_drop}**——"
                "就像摊子铺得更大了，可杂七杂八的开销涨得比卖货还快，这点爷爷您得知道。")
        elif rev_yoy < 0 and ni_yoy < 0:
            add(f"跟去年同期比，生意少了 **{_pct(abs(rev_yoy),0)}%**，钱也少挣了 **{_pct(abs(ni_yoy),0)}%**，"
                "买卖有点收缩，得看看是不是大环境不好。")
    add("")

    # ============ 四、真钱还是白条 ============
    sections.append("真钱还是白条")
    add("## 四、赚的是真钱，还是一张白条？\n")
    add(f"这一条最要紧。账上记着赚了钱不算数，得看兜里真没真收到现钱。"
        f"对{kind}来说，{story['receivable']}")
    if cq is not None:
        if cq >= 1.2:
            cash_judge = ("赚的钱不光全收回来了，还把往年别人欠的账也要回来一些——"
                          "**这钱是实打实的，爷爷放心。**")
        elif cq >= 0.8:
            cash_judge = "赚的钱基本都收回来了，**还算实在。**"
        elif cq >= 0.5:
            cash_judge = "有一部分钱还挂在别人账上没要回来，**得催催账了。**"
        else:
            cash_judge = ("账上写着赚了钱，可真金白银没进来几个——钱都压在别人打的欠条和仓库的货里了，"
                          "**这个爷爷您可得上心，钱没收回来就不算数。**")
        add(f"打个比方：它账上每记着赚 1 块钱，兜里实际收回 **{_num(cq)} 块**。{cash_judge}")
    if cfo is not None:
        add(f"光靠做买卖，这一年净流进兜里 **{_money(cfo)}** 现钱——这是它自己挣来的活钱。")
    if capex is not None:
        add(f"它还花了 **{_money(capex)}** 添置家当。{story['capex']}")
    if fcf is not None:
        if fcf > 0:
            add(f"把添家当的钱也扣掉，手里还能剩下 **{_money(fcf)}**——"
                "这才是真正能拿来分、能拿来还债的余钱。")
        else:
            add(f"添完家当后手头还差 **{_money(abs(fcf))}**，"
                "挣的都不够花的——就像家里正在盖大房子，钱紧巴点，得看这房子盖完值不值。")
    add("")

    # ============ 五、家底和欠账 ============
    sections.append("家底和欠账")
    add("## 五、家底厚不厚？外头欠账多不多？\n")
    if dr is not None:
        if dr <= 0.35:
            debt_judge = "借的不多，家底主要靠自己攒的，**这户人家踏实，抗得住风险。**"
        elif dr <= 0.6:
            debt_judge = "借了一些，但不算过分，正常做生意借点钱不丢人。"
        else:
            debt_judge = "借得不少，每 100 块家当里有 60 多块是借来的——"
            "行情好的时候能多挣，可一旦买卖不好，还债的压力就大了，**爷爷您得记着这个数。**"
        add(f"它这一大家子，每 100 块钱家当里，有 **{_pct(dr,0)} 块是跟别人借的**。{debt_judge}")
    if cr is not None:
        if cr >= 1.5:
            add(f"短期要还的账，它手头能拿出的流动资金是这笔账的 **{_num(cr)} 倍**——短期还钱不用发愁。")
        elif cr >= 1:
            add(f"短期要还的账，手头流动资金是这笔账的 **{_num(cr)} 倍**——勉强够还，不算宽裕。")
        else:
            add(f"短期要还的账比手头的活钱还多（只有 **{_num(cr)} 倍**）——"
                "近期得想法子腾钱还账，这是要盯紧的地方。")
    if roe is not None:
        if roe >= 0.2:
            roe_judge = "这本事很了不得，是本钱能生钱的好买卖。"
        elif roe >= 0.1:
            roe_judge = "这本事不错，钱搁它手里能生钱。"
        else:
            roe_judge = "这本事一般，钱搁它手里生钱慢，还不如存个稳妥的地方。"
        add(f"再说说它替主人家挣钱的本事：您要是掏 100 块给它当本钱，"
            f"一年能给您挣回 **{_pct(roe,0)} 块**。{roe_judge}")
    add(f"看这些数，记得拿{story['peers']}比一比，别跟别的行当硬比。")
    add("")

    # ============ 六、货和欠条 ============
    sections.append("货和欠条")
    add("## 六、货压得多不多？别人欠账要得回来吗？\n")
    add(f"对{kind}来说，{story['inventory']}")
    if inv_days is not None:
        if inv_days >= 180:
            inv_judge = story["inventory_warn"]
        elif inv_days >= 90:
            inv_judge = "这行当里两三个月才算走得动，不算快。"
        else:
            inv_judge = "东西进来了很快就转出去，说明好卖、不压手。"
        add(f"它仓库里的货，平均要 **{inv_days:.0f} 天**才能卖完一遍。{inv_judge}")
    if ar_days is not None:
        if ar_days <= 45:
            ar_judge = "钱要得很快，客人守信用，买卖做得干净。"
        elif ar_days <= 90:
            ar_judge = "钱要得不算慢，还算正常。"
        else:
            ar_judge = "钱要得慢，客人都打着欠条，账期拖得长——钱压在别人手里，不是好事。"
        add(f"货卖出去了，钱平均要 **{ar_days:.0f} 天**才能收回来。{ar_judge}")
    if ar is not None:
        add(f"到这期为止，外头还欠着它 **{_money(ar)}** 没还——"
            "这一笔管家要常盯着，欠条越摞越厚可不是好兆头。")
    add("")

    # ============ 七、要留神的地方 ============
    sections.append("要留神的地方")
    add("## 七、有没有啥要留个心眼的？\n")
    warn = []
    if cq is not None and cq < 0.7:
        warn.append("**赚的钱没全拿到手。** 账上好看，兜里钱少，得催账、看紧欠款。")
    if rev_yoy is not None and ni_yoy is not None and rev_yoy > 0 and ni_yoy < 0:
        warn.append("**买卖大了，钱反倒少挣了。** 开销涨得太快，得查查钱花哪去了。")
    if gm_diff is not None and gm_diff < -0.03:
        warn.append(f"**卖货的差价变薄了。** 同样东西比去年少赚了 {abs(gm_diff)*100:.0f} 块（每 100 块里），"
                    "可能是东西卖降价了，或者本钱涨了。")
    if dr is not None and dr > 0.7:
        warn.append("**欠的外债偏多。** 遇到年景不好，还钱压力会压过来。")
    if inv_days is not None and inv_days > 365:
        warn.append(f"**货压得太久。** {story['inventory_warn']}")
    if ar_days is not None and ar_days > 120:
        warn.append("**欠款收得慢。** 钱老在外头飘着，手里就紧。")
    if fcf is not None and fcf < 0:
        warn.append("**添家当花得比挣得多。** 得看这些投入往后能不能挣回来。")
    if warn:
        for w in warn:
            add(f"- {w}")
    else:
        add("我把账本翻了一遍，**没看出啥特别不还劲的地方**。该收的钱收回来了，"
            "欠账也在合理范围，货也没烂在库里。")
    add("")

    # ============ 八、交个底 ============
    sections.append("给爷爷交底")
    add("## 八、最后，给爷爷交个底\n")

    # 综合打分（0-100，纯内部用于给出态度，不展示术语）
    pts = 0
    cnt = 0
    if roe is not None: pts += min(100, roe*400); cnt += 1
    if cq is not None: pts += min(100, cq*80); cnt += 1
    if dr is not None: pts += max(0, 100-dr*130); cnt += 1
    if nm is not None: pts += min(100, nm*400); cnt += 1
    if rev_yoy is not None: pts += max(0, min(100, 50+rev_yoy*100)); cnt += 1
    score = pts/cnt if cnt else None

    if score is not None and score >= 70:
        attitude = "**我的话：这家公司过得挺好，爷爷您放宽心。**"
        follow = "您也不用天天惦记，隔个一年半载看一回账本就行。"
    elif score is not None and score >= 50:
        attitude = "**我的话：这家公司过得还算安稳，没啥大毛病，但也别指望它发财。**"
        follow = "您可以放心，不过下面这几样还是留个心。"
    else:
        attitude = "**我的话：这家公司眼下有点难处，爷爷您别急着往里贴钱，先看它能不能缓过来。**"
        follow = "要是您已经跟它有牵扯，那下面这几样得盯紧了。"

    add(attitude)
    add("")
    add("往后您就替我盯住这几样，比看那些花花绿绿的数有用：")
    watch = []
    if cq is not None and cq < 1:
        watch.append("**钱能不能收回来**——账上赚的多不算，兜里进钱才算真本事。")
    if rev_yoy is not None and ni_yoy is not None and rev_yoy > 0 and ni_yoy < 0:
        watch.append("**开销别涨得太猛**——买卖大了，钱得跟着多剩才行。")
    if dr is not None and dr > 0.5:
        watch.append("**欠账别越滚越多**——借的钱多了，年景一变就难受。")
    if gm_diff is not None and gm_diff < -0.02:
        watch.append("**卖货的差价别再薄了**——东西不值钱了，挣头就没了。")
    watch.append(f"**{story['watch']}**——对{kind}来说，稳住就没事。")
    if not watch:
        watch = [f"**{story['watch']}**——对{kind}来说，稳住就没事。"]
    for i, w in enumerate(watch[:5], 1):
        add(f"{i}. {w}")
    add("")
    add(f"{follow}")
    add("")

    # ============ 九、投资结论（仅 A股 / 港股） ============
    if invest is not None and invest.get("listed"):
        sections.append("投资结论")
        add("## 九、最后说句实在话：值不值得投资？\n")
        add(f"**爷爷，我把话挑明：{invest['short']}。** {invest['headline']}\n")
        add(invest["grandpa"])
        add("")
        add("**真要投钱，先盯住这几样：**\n")
        for i, c in enumerate(invest["plain_cautions"], 1):
            add(f"{i}. {c}")
        add("")
        add("> " + invest["price_note"] + "\n")
    add("---")
    add("*这份念叨是照着账本上的数说的，图的明白，不做买卖的主意。爷爷您心里有个数就行。*")

    markdown = "\n".join(out)
    return {
        "markdown": markdown,
        "sections": sections,
        "meta": {"entity": entity, "period": period, "score": score,
                 "attitude": attitude, "rev": rev, "ni": ni, "roe": roe, "cq": cq, "dr": dr,
                 "story": story, "invest": invest},
    }
