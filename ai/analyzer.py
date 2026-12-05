"""AI 解读：结构化指标 + 财报文本 -> 结构化点评。
支持两种后端：本地 Ollama（数据不出机器）/ OpenAI 兼容 API（含 CC Switch 代理）。
含数字回填校验，抑制幻觉。
"""
import json
import re
import requests
from pathlib import Path

PROMPT = Path(__file__).parent / "prompts" / "review.txt"
PROMPT_PLAIN = Path(__file__).parent / "prompts" / "review_plain.txt"


def _load_prompt(plain: bool = False) -> str:
    p = PROMPT_PLAIN if plain else PROMPT
    return p.read_text(encoding="utf-8") if p.exists() else ""


def build_context(entity_id: str, period: str, metrics: dict, anomalies: list[str],
                  texts: str = "", history: list[dict] | None = None) -> str:
    lines = [f"主体: {entity_id}  报告期: {period}", "", "【指标数据（唯一可引用的数据源）】"]
    for k, v in metrics.items():
        if v is None or (isinstance(v, float) and v != v):
            continue
        lines.append(f"- {k}: {v:.4f}")
    lines += ["", "【系统检测到的异常】"]
    lines += [f"- {a}" for a in anomalies] or ["- 无"]
    if history:
        lines += ["", "【历史趋势（近若干期，用于讲变化的故事）】"]
        keys = ["revenue", "net_income", "gross_margin", "net_margin", "roe",
                "debt_ratio", "cash_quality", "revenue_yoy", "net_income_yoy"]
        for h in history:
            parts = [f"{h.get('period')}:"]
            for k in keys:
                v = h.get(k)
                if v is not None and v == v:
                    parts.append(f"{k}={v:.4f}")
            lines.append("  ".join(parts))
    if texts:
        lines += ["", "【财报文本片段】", texts[:6000]]
    return "\n".join(lines)


def call_ollama(prompt: str, context: str, model: str = "qwen2.5:7b", host: str = "http://localhost:11434") -> str:
    r = requests.post(f"{host}/api/generate", json={
        "model": model,
        "prompt": f"{prompt}\n\n{context}",
        "stream": False,
        "options": {"num_predict": 4096, "temperature": 0.4},
    }, timeout=300)
    r.raise_for_status()
    return r.json().get("response", "")


def call_openai_compatible(prompt: str, context: str, model: str = "qwen-plus",
                           base_url: str = "http://127.0.0.1:15721/v1", api_key: str = "sk-local") -> str:
    r = requests.post(f"{base_url}/chat/completions", headers={
        "Authorization": f"Bearer {api_key}", "Content-Type": "application/json"
    }, json={
        "model": model,
        "messages": [
            {"role": "system", "content": prompt},
            {"role": "user", "content": context},
        ],
        "temperature": 0.4,
        "max_tokens": 4096,
    }, timeout=300)
    r.raise_for_status()
    return r.json()["choices"][0]["message"]["content"]


def validate_numbers(text: str, metrics: dict) -> tuple[str, list[str]]:
    """校验：文本里出现的数值是否能在指标数据里找到对应值（容差 1%）。
    返回 (清洗后文本, 可疑数值列表)。
    """
    allowed = [v for v in metrics.values() if isinstance(v, (int, float)) and v == v]
    found = re.findall(r"-?\d+(?:\.\d+)?%?", text)
    suspicious = []
    for raw in found:
        num = float(raw.rstrip("%"))
        if "%" in raw:
            num /= 100
        if not any(abs(num - a) < max(abs(a) * 0.01, 1e-6) for a in allowed):
            if num not in (0, 1, 100, 2024, 2025, 2026):
                suspicious.append(raw)
    note = ""
    if suspicious:
        note = "\n\n> ⚠️ 以下数值未在传入数据中找到，请人工核对：" + "、".join(dict.fromkeys(suspicious))
    return text + note, suspicious


def review(entity_id: str, period: str, metrics: dict, anomalies: list[str],
           backend: str = "ollama", model: str = "qwen2.5:7b", texts: str = "") -> str:
    prompt = _load_prompt()
    context = build_context(entity_id, period, metrics, anomalies, texts)
    if backend == "ollama":
        raw = call_ollama(prompt, context, model=model)
    elif backend == "api":
        raw = call_openai_compatible(prompt, context, model=model)
    else:
        raise ValueError(f"未知后端: {backend}")
    return validate_numbers(raw, metrics)[0]


def review_plain(entity_id: str, period: str, metrics: dict, anomalies: list[str],
                 rule_report: str, backend: str = "ollama", model: str = "qwen2.5:7b",
                 history: list[dict] | None = None) -> str:
    """通俗版解读：把规则报告 + 指标数据 + 历史趋势交给 AI，让它详细用人话讲透。"""
    prompt = _load_prompt(plain=True)
    context = build_context(entity_id, period, metrics, anomalies, history=history)
    context += "\n\n【规则报告（数字准确，请保持这些数字不变，只是换个说法）】\n"
    context += rule_report[:10000]
    if backend == "ollama":
        raw = call_ollama(prompt, context, model=model)
    elif backend == "api":
        raw = call_openai_compatible(prompt, context, model=model)
    else:
        raise ValueError(f"未知后端: {backend}")
    return validate_numbers(raw, metrics)[0]
