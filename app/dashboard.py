"""财报分析系统 · 多页面入口。"""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
APP_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(APP_DIR))

import streamlit as st
from theme import inject_css, logo_data_uri
from storage.db import init_db

st.set_page_config(page_title="FinScope 财报分析", page_icon="📊", layout="wide",
                   initial_sidebar_state="collapsed")
inject_css()
init_db()

PAGES_DIR = Path(__file__).parent / "pages"

pg = st.navigation([
    st.Page(PAGES_DIR / "02_data.py", title="数据管理", icon=":material/database:"),
    st.Page(PAGES_DIR / "01_overview.py", title="总览", icon=":material/dashboard:"),
    st.Page(PAGES_DIR / "11_diagnosis.py", title="智能诊断", icon=":material/psychology:"),
    st.Page(PAGES_DIR / "14_financial_review.py", title="财务分析", icon=":material/analytics:"),
    st.Page(PAGES_DIR / "12_deep_report.py", title="深度解读", icon=":material/description:"),
    st.Page(PAGES_DIR / "13_grandpa.py", title="说给爷爷听", icon=":material/forum:"),
    st.Page(PAGES_DIR / "10_panorama.py", title="公司全景", icon=":material/insights:"),
    st.Page(PAGES_DIR / "03_trends.py", title="趋势分析", icon=":material/trending_up:"),
    st.Page(PAGES_DIR / "04_peers.py", title="同行对比", icon=":material/groups:"),
    st.Page(PAGES_DIR / "05_dupont.py", title="杜邦分解", icon=":material/account_tree:"),
    st.Page(PAGES_DIR / "06_alerts.py", title="预警中心", icon=":material/warning:"),
    st.Page(PAGES_DIR / "09_plain_report.py", title="财报体检", icon=":material/article:"),
    st.Page(PAGES_DIR / "07_ai.py", title="AI 解读", icon=":material/auto_awesome:"),
    st.Page(PAGES_DIR / "08_health.py", title="健康评分", icon=":material/monitor_heart:"),
])

# 侧边栏底部状态
with st.sidebar:
    st.divider()
    from storage.db import connect
    conn = connect()
    n = conn.execute("SELECT COUNT(*) FROM financial_facts").fetchone()[0]
    e = conn.execute("SELECT COUNT(DISTINCT entity_id) FROM financial_facts").fetchone()[0]
    conn.close()
    st.caption(f"● 本地数据库 · {e} 个主体 · {n} 条事实")

pg.run()

# 全局页脚：所有页面末端统一显示
_logo = logo_data_uri()
_logo_html = (f'<img src="{_logo}" alt="hollandly" '
              f'style="width:20px;height:20px;object-fit:contain;opacity:.8;'
              f'margin-right:8px;vertical-align:middle">') if _logo else ""
st.markdown(f"""
<div style="margin-top:48px;padding:18px 0 10px;border-top:1px solid #242B38;
            text-align:center;color:#6E7B8E;font-size:.8rem;letter-spacing:.02em">
  {_logo_html}<span style="vertical-align:middle">著作人：hollandly</span>
</div>
""", unsafe_allow_html=True)
