"""指标引擎：从事实长表构建指标宽表，公式来自 config/metrics.yaml。"""
import pandas as pd
from pipeline.normalize import load_yaml
from storage.db import read_facts, upsert_metrics

CFG = load_yaml("metrics.yaml")


def build_wide(facts: pd.DataFrame) -> pd.DataFrame:
    """事实长表 -> 标准科目宽表，并按主体/年度排序。"""
    if facts.empty:
        return pd.DataFrame()
    wide = facts.pivot_table(
        index=["entity_id", "period", "fiscal_year", "report_type"],
        columns="account", values="value", aggfunc="last"
    ).reset_index()
    wide = wide.sort_values(["entity_id", "period"])
    return wide


def add_yoy(wide: pd.DataFrame) -> pd.DataFrame:
    """为每个标准科目增加上一年度同期值（__yoy）与同比差额（__yoy_diff）。
    按 (entity_id, 报告期月日) 匹配 fiscal_year-1，兼容年报/中报/季报混合。
    """
    df = wide.copy()
    accounts = [c for c in df.columns if c not in ("entity_id", "period", "fiscal_year", "report_type")]
    df["mmdd"] = df["period"].str[5:]

    yoy_cols = {}
    for acc in accounts:
        key = f"{acc}__yoy"
        df[key] = float("nan")
        yoy_cols[acc] = key

    for entity, grp in df.groupby("entity_id"):
        lookup = {(int(r.fiscal_year), r.mmdd): idx for idx, r in grp.iterrows()}
        for idx, r in grp.iterrows():
            prev_idx = lookup.get((r.fiscal_year - 1, r.mmdd))
            if prev_idx is None:
                continue
            for acc in accounts:
                df.at[idx, yoy_cols[acc]] = df.at[prev_idx, acc]

    df = df.drop(columns=["mmdd"])
    for acc in accounts:
        df[f"{acc}__yoy_diff"] = df[acc] - df[f"{acc}__yoy"]
    return df


def compute(wide: pd.DataFrame) -> pd.DataFrame:
    """按配置计算所有指标，返回带指标列的宽表。"""
    if wide.empty:
        return wide
    df = wide.copy()

    # 派生科目：新浪利润表没有毛利润字段，用营收-成本补算
    if "gross_profit" not in df.columns and {"revenue", "operating_cost"}.issubset(df.columns):
        df["gross_profit"] = df["revenue"] - df["operating_cost"]

    # 周转率用平均余额作分母（行业标准算法），避免期末值波动失真
    for acc in ["accounts_receivable", "inventory", "total_assets"]:
        if acc in df.columns and f"{acc}__yoy" in df.columns:
            avg = (df[acc] + df[f"{acc}__yoy"]) / 2
            df[f"{acc}_avg"] = avg.where(avg > 0)

    # 先算 equity_multiplier（供杜邦用）
    if {"total_assets", "total_equity"}.issubset(df.columns):
        df["equity_multiplier"] = df["total_assets"] / df["total_equity"]

    for key, cfg in CFG["metrics"].items():
        expr = cfg["expr"]
        try:
            val = df.eval(expr)
            # 同比类指标：基数异常（缺失/极小）会产生畸大倍数，置空避免误报
            if key.endswith("_yoy"):
                val = val.where(val.abs() < 10)
            # 周转率：分母极小会产生畸大值（如茅台应收账款接近0），置空
            if key.endswith("_turnover"):
                val = val.where(val.abs() < 1000)
            df[key] = val
        except Exception as e:
            df[key] = float("nan")
            print(f"[warn] 指标 {key} 计算失败: {e}")

    # 为指标本身 + 杜邦因子生成同比差（归因与异常规则需要）
    if "fiscal_year" in df.columns:
        df["mmdd"] = df["period"].str[5:]
        lookup = {(int(r.fiscal_year), r.mmdd): idx for idx, r in df.iterrows()}
        for key in list(CFG["metrics"].keys()) + ["equity_multiplier"]:
            diff_col = f"{key}__yoy_diff"
            df[diff_col] = float("nan")
            for idx, r in df.iterrows():
                prev_idx = lookup.get((r.fiscal_year - 1, r.mmdd))
                if prev_idx is not None:
                    df.at[idx, diff_col] = df.at[idx, key] - df.at[prev_idx, key]
        df = df.drop(columns=["mmdd"])
    return df


def detect_anomalies(df: pd.DataFrame) -> pd.DataFrame:
    """按配置规则打异常标记，返回新增布尔列。"""
    df = df.copy()
    for rule in CFG.get("anomalies", []):
        try:
            df[rule["id"]] = df.eval(rule["expr"])
        except Exception as e:
            df[rule["id"]] = False
            print(f"[warn] 异常规则 {rule['id']} 失败: {e}")
    return df


def run_and_store(entity_id: str | None = None) -> pd.DataFrame:
    facts = read_facts(entity_id)
    if facts.empty:
        print("没有数据，请先采集")
        return pd.DataFrame()
    wide = build_wide(facts)
    wide = add_yoy(wide)
    df = compute(wide)
    df = detect_anomalies(df)

    # 存指标长表
    metric_cols = list(CFG["metrics"].keys()) + ["equity_multiplier"]
    rows = []
    for _, r in df.iterrows():
        for m in metric_cols:
            v = r.get(m)
            if pd.notna(v):
                rows.append({"entity_id": r["entity_id"], "period": r["period"], "metric": m, "value": float(v)})
    if rows:
        upsert_metrics(pd.DataFrame(rows))
    return df


if __name__ == "__main__":
    df = run_and_store()
    print(f"计算完成，共 {len(df)} 行")
    if not df.empty:
        cols = ["entity_id", "period"] + list(CFG["metrics"].keys())[:6]
        print(df[[c for c in cols if c in df.columns]].to_string(index=False))
