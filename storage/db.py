"""SQLite 存储层：事实长表 + 指标宽表 + 主体表 + 映射表。"""
import sqlite3
from pathlib import Path
import pandas as pd

DB_PATH = Path(__file__).resolve().parents[1] / "data" / "db" / "finance.db"


def connect():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def init_db():
    conn = connect()
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS entities (
        entity_id   TEXT PRIMARY KEY,
        name        TEXT,
        source      TEXT NOT NULL,          -- a_share / hk_share / internal
        currency    TEXT NOT NULL DEFAULT 'CNY',
        industry    TEXT
    );

    -- 三源统一的事实长表
    CREATE TABLE IF NOT EXISTS financial_facts (
        entity_id   TEXT NOT NULL,
        period      TEXT NOT NULL,          -- YYYY-MM-DD 报告期末
        fiscal_year INTEGER NOT NULL,
        report_type TEXT NOT NULL,          -- annual / interim / quarterly
        account     TEXT NOT NULL,          -- 标准科目 key
        raw_account TEXT,                   -- 原始科目名
        value       REAL NOT NULL,
        currency    TEXT NOT NULL,
        unit        TEXT NOT NULL DEFAULT '元',
        source      TEXT NOT NULL,
        updated_at  TEXT DEFAULT CURRENT_TIMESTAMP,
        PRIMARY KEY (entity_id, period, account, source)
    );
    CREATE INDEX IF NOT EXISTS idx_facts_entity_period ON financial_facts(entity_id, period);
    CREATE INDEX IF NOT EXISTS idx_facts_account ON financial_facts(account);

    -- 指标宽表：一行 = 一个主体一个报告期
    CREATE TABLE IF NOT EXISTS metric_results (
        entity_id   TEXT NOT NULL,
        period      TEXT NOT NULL,
        metric      TEXT NOT NULL,
        value       REAL,
        PRIMARY KEY (entity_id, period, metric)
    );

    -- 科目映射（持久化，允许用户在看板里维护）
    CREATE TABLE IF NOT EXISTS account_mapping (
        source        TEXT NOT NULL,
        raw_account   TEXT NOT NULL,
        standard_key  TEXT NOT NULL,
        PRIMARY KEY (source, raw_account)
    );

    -- 公司档案（中文名搜索后抓取，避免反复请求外部接口）
    CREATE TABLE IF NOT EXISTS company_profiles (
        entity_id   TEXT PRIMARY KEY,
        name        TEXT,
        market      TEXT,
        industry    TEXT,
        summary     TEXT,
        business    TEXT,
        listed_at   TEXT,
        chairman    TEXT,
        employees   TEXT,
        website     TEXT,
        extra       TEXT,
        updated_at  TEXT DEFAULT CURRENT_TIMESTAMP
    );

    -- AI 解读缓存
    CREATE TABLE IF NOT EXISTS ai_reviews (
        entity_id   TEXT NOT NULL,
        period      TEXT NOT NULL,
        model       TEXT,
        content     TEXT,
        created_at  TEXT DEFAULT CURRENT_TIMESTAMP,
        PRIMARY KEY (entity_id, period, model)
    );
    """)
    conn.commit()
    conn.close()


def upsert_entities(rows: list[dict]):
    conn = connect()
    conn.executemany(
        "INSERT INTO entities(entity_id,name,source,currency,industry) VALUES(:entity_id,:name,:source,:currency,:industry) "
        "ON CONFLICT(entity_id) DO UPDATE SET name=excluded.name, industry=excluded.industry",
        rows,
    )
    conn.commit()
    conn.close()


def upsert_profile(profile: dict):
    """保存公司档案。"""
    cols = ["entity_id", "name", "market", "industry", "summary", "business",
            "listed_at", "chairman", "employees", "website", "extra"]
    row = {c: profile.get(c, "") or "" for c in cols}
    conn = connect()
    conn.execute(
        f"INSERT INTO company_profiles({','.join(cols)}) VALUES({','.join(':'+c for c in cols)}) "
        "ON CONFLICT(entity_id) DO UPDATE SET " + ",".join(f"{c}=excluded.{c}" for c in cols[1:])
        + ", updated_at=CURRENT_TIMESTAMP",
        row,
    )
    conn.commit()
    conn.close()


def read_profile(entity_id: str) -> dict | None:
    conn = connect()
    cur = conn.execute("SELECT * FROM company_profiles WHERE entity_id=?", (entity_id,))
    cols = [d[0] for d in cur.description]
    r = cur.fetchone()
    conn.close()
    return dict(zip(cols, r)) if r else None


def upsert_facts(df: pd.DataFrame):
    """df 列：entity_id, period, fiscal_year, report_type, account, raw_account, value, currency, unit, source"""
    cols = ["entity_id", "period", "fiscal_year", "report_type", "account",
            "raw_account", "value", "currency", "unit", "source"]
    conn = connect()
    conn.executemany(
        f"INSERT INTO financial_facts({','.join(cols)}) VALUES({','.join(':'+c for c in cols)}) "
        "ON CONFLICT(entity_id,period,account,source) DO UPDATE SET value=excluded.value, "
        "raw_account=excluded.raw_account, updated_at=CURRENT_TIMESTAMP",
        df[cols].to_dict("records"),
    )
    conn.commit()
    conn.close()


def upsert_metrics(df: pd.DataFrame):
    conn = connect()
    conn.executemany(
        "INSERT INTO metric_results(entity_id,period,metric,value) VALUES(:entity_id,:period,:metric,:value) "
        "ON CONFLICT(entity_id,period,metric) DO UPDATE SET value=excluded.value",
        df.to_dict("records"),
    )
    conn.commit()
    conn.close()


def read_facts(entity_id: str | None = None) -> pd.DataFrame:
    conn = connect()
    q = "SELECT * FROM financial_facts"
    if entity_id:
        q += " WHERE entity_id=?"
        df = pd.read_sql(q, conn, params=(entity_id,))
    else:
        df = pd.read_sql(q, conn)
    conn.close()
    return df


def read_metrics(entity_id: str | None = None) -> pd.DataFrame:
    conn = connect()
    q = "SELECT * FROM metric_results"
    if entity_id:
        q += " WHERE entity_id=?"
        df = pd.read_sql(q, conn, params=(entity_id,))
    else:
        df = pd.read_sql(q, conn)
    conn.close()
    return df


def wide_metrics(entity_id: str | None = None) -> pd.DataFrame:
    """把指标长表转宽表：行=主体×报告期，列=指标。"""
    df = read_metrics(entity_id)
    if df.empty:
        return df
    wide = df.pivot_table(index=["entity_id", "period"], columns="metric", values="value", aggfunc="last")
    return wide.reset_index()


if __name__ == "__main__":
    init_db()
    print("DB initialized:", DB_PATH)
