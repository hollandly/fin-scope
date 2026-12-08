"""设计系统：配色、Plotly 主题、自定义 HTML 组件。
中国习惯：涨=红，跌=绿。
"""
import plotly.graph_objects as go

# 语义配色（涨红跌绿）
UP = "#E5484D"
DOWN = "#30A46C"
ACCENT = "#4F8EF7"
ACCENT2 = "#8B5CF6"
TEAL = "#12A594"
AMBER = "#F5A524"
MUTED = "#8B98A9"
GRID = "#242B38"
CARD = "#161B25"
TEXT = "#E6EDF3"

SECTOR_COLORS = ["#4F8EF7", "#12A594", "#F5A524", "#8B5CF6", "#E5484D", "#30A46C", "#EC4899", "#14B8A6"]

PLOTLY_LAYOUT = dict(
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="rgba(0,0,0,0)",
    font=dict(color=TEXT, size=12, family="-apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif"),
    margin=dict(l=48, r=24, t=48, b=40),
    hoverlabel=dict(bgcolor="#1A1F2B", font_color=TEXT, bordercolor=GRID),
    xaxis=dict(gridcolor=GRID, zerolinecolor=GRID, showline=False),
    yaxis=dict(gridcolor=GRID, zerolinecolor=GRID, showline=False),
    legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1, font=dict(size=11)),
    title=dict(font=dict(size=15, color=TEXT), x=0.01, xanchor="left"),
)


def style_plot(fig: go.Figure, height: int = 360) -> go.Figure:
    fig.update_layout(**PLOTLY_LAYOUT, height=height)
    return fig


def inject_css():
    """注入全局自定义 CSS。"""
    css = """
    <style>
    /* 全局排版 */
    .block-container { padding-top: 2rem; padding-bottom: 3rem; max-width: 1520px; margin: 0 auto; }
    h1 { font-size: 1.9rem !important; font-weight: 650 !important; letter-spacing: -.02em; }
    h2 { font-size: 1.3rem !important; font-weight: 600 !important; margin-top: 1.6rem !important; }
    h3 { font-size: 1.05rem !important; font-weight: 600 !important; }
    [data-testid="stSidebar"] { background: #121722; border-right: 1px solid #242B38; }
    [data-testid="stSidebar"] .stRadio label { font-size: .92rem; }

    /* 顶部品牌条 */
    .brand { display:flex; align-items:center; gap:12px; padding: 4px 0 18px; border-bottom:1px solid #242B38; margin-bottom: 20px; }
    .brand-mark { width:34px; height:34px; border-radius:9px; background:linear-gradient(135deg,#4F8EF7,#8B5CF6);
                  display:flex; align-items:center; justify-content:center; font-weight:700; font-size:17px; color:#fff; }
    .brand-title { font-size:1.05rem; font-weight:650; letter-spacing:-.01em; }
    .brand-sub { font-size:.72rem; color:#8B98A9; margin-top:1px; }

    /* 指标卡片 */
    .kpi-grid { display:grid; grid-template-columns: repeat(auto-fit, minmax(150px,1fr)); gap:12px; margin: 14px 0 22px; }
    .kpi { background:#161B25; border:1px solid #242B38; border-radius:12px; padding:15px 16px; position:relative; overflow:hidden; }
    .kpi::before { content:''; position:absolute; left:0; top:0; bottom:0; width:3px; background:var(--kpi-accent,#4F8EF7); }
    .kpi-label { font-size:.76rem; color:#8B98A9; letter-spacing:.02em; }
    .kpi-value { font-size:1.55rem; font-weight:650; letter-spacing:-.02em; margin:6px 0 2px; font-variant-numeric: tabular-nums; }
    .kpi-delta { font-size:.76rem; font-weight:500; }
    .up { color:#E5484D; } .down { color:#30A46C; } .flat { color:#8B98A9; }

    /* 状态徽章 */
    .badge { display:inline-block; padding:3px 9px; border-radius:20px; font-size:.72rem; font-weight:550; }
    .badge-ok { background:rgba(48,164,108,.14); color:#30A46C; }
    .badge-warn { background:rgba(245,165,36,.14); color:#F5A524; }
    .badge-danger { background:rgba(229,72,77,.14); color:#E5484D; }
    .badge-info { background:rgba(79,142,247,.14); color:#4F8EF7; }

    /* 章节标题 */
    .panel-head { display:flex; align-items:flex-start; gap:11px; margin:20px 0 10px; }
    .panel-bar { width:3px; align-self:stretch; min-height:22px; border-radius:2px; background:#4F8EF7; }
    .panel-title { font-size:1rem; font-weight:600; line-height:1.3; }
    .panel-desc { font-size:.78rem; color:#8B98A9; }

    /* 健康分环形 */
    .score-wrap { display:flex; align-items:center; gap:22px; }
    .score-num { font-size:2.6rem; font-weight:700; letter-spacing:-.03em; line-height:1; }

    /* 表格 */
    [data-testid="stDataFrame"] { border:1px solid #242B38; border-radius:10px; overflow:hidden; }

    /* 按钮微调 */
    .stButton>button { border-radius:8px; font-weight:550; }

    /* ================= 移动端响应式 ================= */
    @media (max-width: 768px) {
      /* 主内容区内边距收紧 */
      .block-container { padding: 1rem 1.1rem 4rem !important; max-width: 100% !important; }
      /* 标题字号下调 */
      h1 { font-size: 1.45rem !important; }
      h2 { font-size: 1.15rem !important; margin-top: 1.2rem !important; }
      h3 { font-size: 1rem !important; }
      /* Streamlit 列在窄屏堆叠：让列容器换行，每列占满宽 */
      [data-testid="stHorizontalBlock"] { flex-wrap: wrap !important; gap: 0.6rem !important; }
      [data-testid="stHorizontalBlock"] > [data-testid="stColumn"] {
        flex: 1 1 100% !important; min-width: 100% !important; width: 100% !important;
      }
      /* 但 2 项以内的紧凑列（如选择器）保持并排，避免过长 */
      [data-testid="stHorizontalBlock"]:has(> [data-testid="stColumn"]:nth-child(2):last-child)
        > [data-testid="stColumn"] { flex: 1 1 calc(50% - 0.3rem) !important; min-width: 0 !important; width: auto !important; }
      /* 图表容器自适应 */
      .js-plotly-plot, .plotly-graph-div { width: 100% !important; }
      .js-plotly-plot .plotly .main-svg { max-width: 100%; }
      /* 表格可横向滚动，不再挤压变形 */
      [data-testid="stDataFrame"] { overflow-x: auto !important; -webkit-overflow-scrolling: touch; }
      [data-testid="stDataFrame"] > div { min-width: max-content; }
      /* KPI / 卡片网格：窄屏两列，超窄一列 */
      .kpi-grid { grid-template-columns: repeat(2, minmax(0,1fr)) !important; gap: 8px !important; }
      .kpi { padding: 12px 13px !important; }
      .kpi-value { font-size: 1.3rem !important; }
      /* 指标卡 */
      .dash-card { padding: 14px 15px !important; }
      .dash-value { font-size: 1.35rem !important; }
      .dash-score { font-size: 2.2rem !important; }
      /* 故事卡 / 数字块 */
      .story-card { padding: 16px 17px !important; }
      .story-head { gap: 10px !important; }
      .story-icon { width: 38px; height: 38px; font-size: 20px !important; }
      .story-title { font-size: 1.02rem !important; }
      .big-num { font-size: 1.6rem !important; }
      /* 品牌条：图标不被挤压，副标题换行 */
      .brand { padding-bottom: 12px !important; margin-bottom: 14px !important; gap: 9px !important; }
      .brand-mark { flex-shrink: 0 !important; width: 32px !important; height: 32px !important; }
      .brand-title { font-size: .98rem !important; }
      .brand-sub { font-size: .68rem !important; line-height: 1.4 !important; }
      /* 页脚 */
      .grandpa-wrap p, .grandpa-wrap li { font-size: 1rem !important; line-height: 1.8 !important; }
      /* 按钮更宽更好点 */
      .stButton>button { min-height: 42px; }
    }
    @media (max-width: 480px) {
      .block-container { padding-left: 0.8rem !important; padding-right: 0.8rem !important; }
      .kpi-grid { grid-template-columns: 1fr 1fr !important; }
      [data-testid="stHorizontalBlock"]:has(> [data-testid="stColumn"]:nth-child(3))
        > [data-testid="stColumn"] { flex: 1 1 100% !important; min-width: 100% !important; }
      .hero-title { font-size: 1.35rem !important; }
    }
    </style>
    """
    import streamlit as st
    st.markdown(css, unsafe_allow_html=True)


def brand():
    import streamlit as st
    st.markdown("""
    <div class="brand">
      <div class="brand-mark">F</div>
      <div><div class="brand-title">FinScope · 财报分析系统</div>
      <div class="brand-sub">A股 · 港股 · 自有财务　|　本地研究终端</div></div>
    </div>""", unsafe_allow_html=True)


def kpi(label: str, value: str, delta: str | None = None, delta_dir: str = "flat", accent: str = ACCENT):
    color = {"up": UP, "down": DOWN, "flat": MUTED}[delta_dir]
    d = f'<div class="kpi-delta" style="color:{color}">{delta}</div>' if delta else ""
    return f"""<div class="kpi" style="--kpi-accent:{accent}">
      <div class="kpi-label">{label}</div>
      <div class="kpi-value">{value}</div>{d}</div>"""


def kpi_row(items: list[dict]):
    import streamlit as st
    html = '<div class="kpi-grid">' + "".join(
        kpi(i["label"], i["value"], i.get("delta"), i.get("dir", "flat"), i.get("accent", ACCENT))
        for i in items
    ) + "</div>"
    st.markdown(html, unsafe_allow_html=True)


def badge(text: str, kind: str = "info"):
    return f'<span class="badge badge-{kind}">{text}</span>'


def panel(title: str, desc: str = ""):
    """章节标题（不包裹内容，避免 Streamlit widget 跳出 DOM 导致错位）。"""
    import streamlit as st
    desc_html = f'<div class="panel-desc" style="margin-top:2px">{desc}</div>' if desc else ""
    st.markdown(f'<div class="panel-head"><div class="panel-bar"></div>'
                f'<div><div class="panel-title">{title}</div>{desc_html}</div></div>',
                unsafe_allow_html=True)


def panel_end():
    """兼容旧调用，不再输出闭合标签。"""
    pass


def fmt_pct(v, digits=1):
    if v is None or v != v:
        return "—"
    return f"{v*100:.{digits}f}%"


def fmt_num(v, digits=2):
    if v is None or v != v:
        return "—"
    return f"{v:.{digits}f}"


def fmt_money(v):
    """按亿元/万元自适应显示。"""
    if v is None or v != v:
        return "—"
    a = abs(v)
    if a >= 1e8:
        return f"{v/1e8:.2f}亿"
    if a >= 1e4:
        return f"{v/1e4:.2f}万"
    return f"{v:.0f}"


# ===== 新增：现代仪表盘组件 =====

def inject_css_v2():
    """增强版 CSS：卡片、评分环、章节、网格布局。"""
    import streamlit as st
    st.markdown("""
    <style>
    .dash-card { background:#161B25; border:1px solid #242B38; border-radius:14px; padding:20px 22px; height:100%; }
    .dash-card:hover { border-color:#3A4557; }
    .dash-label { font-size:.78rem; color:#8B98A9; letter-spacing:.03em; font-weight:500; }
    .dash-value { font-size:1.7rem; font-weight:650; letter-spacing:-.02em; margin:8px 0 4px; font-variant-numeric:tabular-nums; }
    .dash-sub { font-size:.75rem; color:#8B98A9; }
    .dash-score { font-size:2.8rem; font-weight:700; letter-spacing:-.03em; line-height:1; }
    .section-num { display:inline-flex; align-items:center; justify-content:center; width:26px; height:26px;
                   border-radius:7px; background:#4F8EF7; color:#fff; font-size:.8rem; font-weight:600; margin-right:10px; }
    .verdict-box { background:linear-gradient(90deg,rgba(79,142,247,.12),transparent);
                   border-left:3px solid #4F8EF7; border-radius:6px; padding:14px 18px; margin:14px 0; }
    .verdict-text { font-size:.95rem; line-height:1.6; }
    .metric-row { display:flex; justify-content:space-between; align-items:center; padding:9px 0;
                  border-bottom:1px solid #242B38; font-size:.83rem; }
    .metric-row:last-child { border-bottom:none; }
    .bar-track { flex:1; height:6px; background:#242B38; border-radius:3px; margin:0 14px; overflow:hidden; }
    .bar-fill { height:100%; border-radius:3px; }
    .hero-title { font-size:1.6rem; font-weight:650; letter-spacing:-.02em; margin-bottom:4px; }
    .hero-sub { font-size:.85rem; color:#8B98A9; margin-bottom:22px; }
    /* 图解卡片（说给爷爷听） */
    .story-card { background:#161B25; border:1px solid #242B38; border-radius:16px; padding:22px 24px; margin:14px 0; }
    .story-head { display:flex; align-items:center; gap:14px; margin-bottom:16px; }
    .story-icon { width:46px; height:46px; border-radius:13px; display:flex; align-items:center; justify-content:center;
                  font-size:24px; background:rgba(79,142,247,.12); flex-shrink:0; }
    .story-title { font-size:1.15rem; font-weight:650; letter-spacing:-.01em; }
    .story-lead { font-size:.86rem; color:#8B98A9; margin-top:3px; }
    .story-text { font-size:.98rem; line-height:1.85; color:#C9D4E2; }
    .story-text b { color:#E6EDF3; font-weight:650; }
    .big-num { font-size:2.1rem; font-weight:750; letter-spacing:-.02em; line-height:1; font-variant-numeric:tabular-nums; }
    .num-card { background:#121722; border:1px solid #242B38; border-radius:12px; padding:16px 14px; text-align:center; height:100%; }
    .num-label { font-size:.76rem; color:#8B98A9; margin-top:10px; line-height:1.4; }
    .num-icon { font-size:20px; }
    .story-tip { background:rgba(245,165,36,.09); border:1px solid rgba(245,165,36,.22); border-radius:9px;
                 padding:12px 16px; font-size:.9rem; color:#E8C98A; line-height:1.7; margin-top:14px; }
    .story-tip b { color:#F5A524; }

    /* ---- 移动端：v2 组件自适应 ---- */
    @media (max-width: 768px) {
      .dash-card { padding: 14px 15px !important; }
      .dash-value { font-size: 1.35rem !important; }
      .dash-score { font-size: 2.1rem !important; }
      .hero-title { font-size: 1.35rem !important; }
      .verdict-text { font-size: .9rem !important; }
      .story-card { padding: 16px 17px !important; }
      .story-head { gap: 10px !important; }
      .story-icon { width: 38px; height: 38px; font-size: 20px !important; }
      .story-title { font-size: 1.02rem !important; }
      .story-lead, .story-text { font-size: .9rem !important; }
      .big-num { font-size: 1.6rem !important; }
      .num-card { padding: 12px 8px !important; }
      .num-label { font-size: .72rem !important; }
      .metric-row { font-size: .78rem !important; }
    }
    </style>
    """, unsafe_allow_html=True)


def dash_card(label: str, value: str, sub: str = "", color: str = ACCENT) -> str:
    return f'''<div class="dash-card" style="border-top:2px solid {color}">
      <div class="dash-label">{label}</div>
      <div class="dash-value" style="color:{color}">{value}</div>
      <div class="dash-sub">{sub}</div></div>'''


def dash_row(items: list[dict]):
    import streamlit as st
    cols = st.columns(len(items))
    for col, item in zip(cols, items):
        with col:
            st.markdown(dash_card(item["label"], item["value"], item.get("sub", ""),
                                  item.get("color", ACCENT)), unsafe_allow_html=True)


def section(num: int, title: str, sub: str = ""):
    import streamlit as st
    s = f'<div class="panel-head"><span class="section-num">{num}</span><div>' + \
        f'<div class="panel-title">{title}</div>'
    if sub:
        s += f'<div class="panel-desc">{sub}</div>'
    s += '</div></div>'
    st.markdown(s, unsafe_allow_html=True)


def verdict(text: str, tone: str = "info"):
    """重点结论框。支持 **粗体** 语法（unsafe_allow_html 下需手动转 strong）。"""
    import re
    import streamlit as st
    colors = {"info": ACCENT, "good": DOWN, "warn": AMBER, "bad": UP}
    c = colors.get(tone, ACCENT)
    # unsafe_allow_html=True 时不解析 Markdown，手动把 **x** 转成 <strong>x</strong>
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    st.markdown(f'''<div class="verdict-box" style="border-left-color:{c};
      background:linear-gradient(90deg,{c}18,transparent)">
      <div class="verdict-text">{text}</div></div>''', unsafe_allow_html=True)


def score_bar(label: str, score: float, color: str = ACCENT):
    """带标签的评分条。"""
    return f'''<div class="metric-row"><span>{label}</span>
      <div class="bar-track"><div class="bar-fill" style="width:{score:.0f}%;background:{color}"></div></div>
      <strong style="min-width:34px;text-align:right">{score:.0f}</strong></div>'''


def hero(title: str, sub: str):
    import streamlit as st
    st.markdown(f'<div class="hero-title">{title}</div><div class="hero-sub">{sub}</div>',
                unsafe_allow_html=True)


# ===== 图解卡片组件（说给爷爷听） =====
import re as _re

def _rich(text: str) -> str:
    """把 **粗体** 转 strong。"""
    return _re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)


def story_card(icon: str, title: str, lead: str, text: str = "", color: str = ACCENT):
    """故事卡：生活化图标 + 标题 + 一段大白话正文。"""
    import streamlit as st
    body = f'<div class="story-text">{_rich(text)}</div>' if text else ""
    st.markdown(f'''<div class="story-card">
      <div class="story-head">
        <div class="story-icon" style="background:{color}18">{icon}</div>
        <div><div class="story-title">{title}</div><div class="story-lead">{lead}</div></div>
      </div>{body}</div>''', unsafe_allow_html=True)


def num_tiles(items: list[dict]):
    """一排数字高亮块：每项 {icon, value, label, color}。"""
    import streamlit as st
    cols = st.columns(len(items))
    for col, it in zip(cols, items):
        c = it.get("color", ACCENT)
        with col:
            st.markdown(f'''<div class="num-card">
              <div class="num-icon">{it.get("icon","")}</div>
              <div class="big-num" style="color:{c}">{it["value"]}</div>
              <div class="num-label">{it["label"]}</div></div>''', unsafe_allow_html=True)


def story_tip(text: str):
    """暖色提示条：给长辈的叮嘱/结论。"""
    import streamlit as st
    st.markdown(f'<div class="story-tip">💡 {_rich(text)}</div>', unsafe_allow_html=True)


# ===== 移动端辅助 =====
def mobile_hint():
    """在页面顶部注入一段提示（仅手机可见）：告诉用户列已自动堆叠。
    纯 CSS 控制显示，无需 JS 回传视口宽度。
    """
    import streamlit as st
    st.markdown("""
    <div class="mobile-only" style="display:none;font-size:.78rem;color:#8B98A9;
         padding:8px 12px;background:rgba(79,142,247,.08);border-radius:8px;margin-bottom:12px">
      📱 已切换为手机布局，多列内容已自动改为上下排列。
    </div>
    <style>
      @media (max-width: 768px) { .mobile-only { display:block !important; } }
    </style>
    """, unsafe_allow_html=True)
