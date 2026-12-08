"""内置示例数据：云端无法访问行情接口时，一键加载真实样例，先体验完整分析流程。

数据来自公开财报，仅用于演示，不构成投资建议。
"""
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SAMPLE_DIR = ROOT / "data" / "sample"


def load_facts() -> pd.DataFrame:
    p = SAMPLE_DIR / "demo_facts.json"
    if not p.exists():
        return pd.DataFrame()
    # 港股代码必须保留前导 0（00700），否则读成 700 会和公司档案对不上
    return pd.read_json(p, dtype={"entity_id": str})


def load_profiles() -> dict:
    p = SAMPLE_DIR / "demo_profiles.json"
    if not p.exists():
        return {}
    return json.loads(p.read_text(encoding="utf-8"))


def available() -> list[dict]:
    profiles = load_profiles()
    out = []
    for key, prof in profiles.items():
        if not prof:
            continue
        market = prof.get("market", "")
        out.append({
            "entity_id": key,
            "name": prof.get("name") or key,
            "market": market,
            "industry": prof.get("industry", ""),
        })
    return out
