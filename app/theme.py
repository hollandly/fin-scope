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
    .block-container { padding-top: 2.6rem; padding-bottom: 3rem; max-width: 1400px; }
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
