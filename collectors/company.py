"""公司资料：中文名/代码搜索 + 公司档案抓取。

A 股名称表走 AkShare stock_info_a_code_name（非行情接口），
港股名称表走新浪港股列表（避开东财 push2 限流），并补一份常见港股中文名映射。
公司档案：A 股用巨潮 stock_profile_cninfo，港股用东财 F10 stock_hk_company_profile_em。
"""
from functools import lru_cache

import pandas as pd

try:
    import akshare as ak
except ImportError:
    ak = None

# 常见港股中文名兜底映射（新浪列表只覆盖约 120 只，这里补充热门标的）
HK_COMMON = {
    "腾讯控股": "00700", "腾讯": "00700",
    "阿里巴巴": "09988", "阿里巴巴集团": "09988", "阿里": "09988",
    "美团": "03690", "美团外卖": "03690",
    "小米集团": "01810", "小米": "01810",
    "中芯国际": "00981", "比亚迪股份": "01211", "比亚迪": "01211",
    "中国平安": "02318", "招商银行": "03968",
    "中国移动": "00941", "中国联通": "00762", "中国电信": "00728",
    "香港交易所": "00388", "港交所": "00388",
    "汇丰控股": "00005", "友邦保险": "01299",
    "京东集团": "09618", "京东": "09618",
    "网易": "09999", "百度集团": "09888", "百度": "09888",
    "快手": "01024", "哔哩哔哩": "09626",
    "药明生物": "02269", "药明康德": "02359",
    "中国海洋石油": "00883", "中国石油股份": "00857", "中国石化": "00386",
    "华润啤酒": "00291", "青岛啤酒股份": "00168",
    "李宁": "02331", "安踏体育": "02020",
}


@lru_cache(maxsize=8)
def name_table(market: str) -> pd.DataFrame:
    """返回代码-名称表，列：code / name / market。进程内缓存。"""
    if ak is None:
        return pd.DataFrame(columns=["code", "name", "market"])
    try:
        if market == "a_share":
            df = ak.stock_info_a_code_name()
            out = pd.DataFrame({"code": df["code"].astype(str).str.zfill(6),
                                "name": df["name"].astype(str).str.replace(r"\s+", "", regex=True)})
        elif market == "hk_share":
            df = ak.stock_hk_spot_sina()
            out = pd.DataFrame({"code": df["代码"].astype(str).str.zfill(5),
                                "name": df["中文名称"].astype(str).str.strip()})
            extra = pd.DataFrame({"code": list(HK_COMMON.values()), "name": list(HK_COMMON.keys())})
            out = pd.concat([out, extra], ignore_index=True).drop_duplicates("code")
        else:
            return pd.DataFrame(columns=["code", "name", "market"])
        out["market"] = market
        return out.dropna().reset_index(drop=True)
    except Exception as e:
        print(f"[warn] 名称表 {market}: {e}")
        return pd.DataFrame(columns=["code", "name", "market"])


def search(query: str, market: str | None = None, limit: int = 8) -> list[dict]:
    """按中文名或代码搜索标的。market 为 None 时同时搜 A 股和港股。"""
    q = str(query or "").strip()
    if not q:
        return []
    markets = [market] if market else ["a_share", "hk_share"]
    q_up = q.upper()
    out = []
    for m in markets:
        tbl = name_table(m)
        if tbl.empty:
            continue
        code_hit = tbl[tbl["code"].str.upper() == q_up]
        name_hit = tbl[tbl["name"].str.contains(q, case=False, na=False)]
        hit = pd.concat([code_hit, name_hit[~name_hit.index.isin(code_hit.index)]]).head(limit)
        for _, r in hit.iterrows():
            out.append({"code": r["code"], "name": r["name"], "market": m})
    # 代码精确匹配优先，名称前缀次之
    out.sort(key=lambda x: (x["code"].upper() != q_up, not x["name"].startswith(q)))
    seen = set()
    uniq = []
    for x in out:
        key = (x["market"], x["code"])
        if key not in seen:
            seen.add(key)
            uniq.append(x)
    return uniq[:limit]


def resolve(query: str, market: str | None = None) -> tuple[str, str] | None:
    """把用户输入解析为 (代码, 市场)。纯代码直接返回，中文名取最佳匹配。"""
    q = str(query or "").strip()
    if not q:
        return None
    digits = q.replace(".", "").replace("HK", "").replace("hk", "")
    if market == "a_share" and digits.isdigit() and len(digits) == 6:
        return digits, market
    if market == "hk_share" and digits.isdigit() and 1 <= len(digits) <= 5:
        return digits.zfill(5), market
    hits = search(q, market, limit=1)
    if hits:
        return hits[0]["code"], hits[0]["market"]
    if q.isdigit():
        if market == "hk_share" or len(q) == 5:
            return q.zfill(5), "hk_share"
        if len(q) == 6:
            return q, "a_share"
    return None


def fetch_profile(code: str, market: str) -> dict:
    """抓取公司档案。失败时返回带 code/market 的最小字典，不抛异常。"""
    result = {
        "entity_id": code, "market": market, "name": code, "industry": "",
        "summary": "", "business": "", "listed_at": "", "chairman": "",
        "employees": "", "website": "", "extra": "",
    }
    if ak is None:
        return result
    try:
        if market == "a_share":
            df = ak.stock_profile_cninfo(symbol=code)
            if df is not None and not df.empty:
                r = df.iloc[0]
                result.update({
                    "name": _s(r.get("公司名称")) or _s(r.get("A股简称")) or code,
                    "industry": _s(r.get("所属行业")),
                    "business": _s(r.get("主营业务")),
                    "summary": _s(r.get("机构简介")) or _s(r.get("经营范围")),
                    "listed_at": _s(r.get("上市日期")),
                    "chairman": _s(r.get("法人代表")),
                    "website": _s(r.get("官方网站")),
                    "extra": _s(r.get("入选指数")),
                })
        elif market == "hk_share":
            df = ak.stock_hk_company_profile_em(symbol=code)
            if df is not None and not df.empty:
                r = df.iloc[0]
                result.update({
                    "name": _s(r.get("公司名称")) or code,
                    "industry": _s(r.get("所属行业")),
                    "summary": _s(r.get("公司介绍")),
                    "business": _s(r.get("公司介绍")),
                    "listed_at": _s(r.get("公司成立日期")),
                    "chairman": _s(r.get("董事长")),
                    "employees": _s(r.get("员工人数")),
                    "website": _s(r.get("公司网址")),
                    "extra": _s(r.get("英文名称")),
                })
    except Exception as e:
        print(f"[warn] 公司档案 {market}:{code}: {e}")
    return result


def _s(v) -> str:
    if v is None or (isinstance(v, float) and v != v):
        return ""
    s = str(v).strip()
    return "" if s in ("nan", "None", "-") else s
