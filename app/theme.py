"""设计系统：配色、Plotly 主题、自定义 HTML 组件。
中国习惯：涨=红，跌=绿。
"""
import html as _html
import re as _re_tbl

import pandas as pd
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

    /* 顶部品牌条（v3：精致渐变品牌卡） */
    .brand-v3 { position:relative; display:flex; align-items:center; gap:14px;
                padding:14px 18px; margin-bottom:22px; border-radius:14px;
                border:1px solid rgba(79,142,247,.20);
                background:linear-gradient(110deg,rgba(79,142,247,.11) 0%,rgba(139,92,246,.07) 46%,rgba(22,27,37,.28) 100%);
                overflow:hidden; }
    .brand-v3::before { content:''; position:absolute; left:0; top:0; bottom:0; width:3px;
                        background:linear-gradient(180deg,#4F8EF7,#8B5CF6); }
    .brand-v3::after { content:''; position:absolute; right:-46px; top:-68px; width:190px; height:190px;
                       border-radius:50%; background:radial-gradient(circle,rgba(139,92,246,.17),transparent 70%);
                       pointer-events:none; }
    .brand-mark-v3 { position:relative; z-index:1; width:42px; height:42px; border-radius:11px; flex-shrink:0;
                     display:flex; align-items:center; justify-content:center;
                     background:linear-gradient(135deg,#F7F9FF 0%,#E6EBFF 100%);
                     border:1px solid rgba(90,70,220,.22);
                     box-shadow:0 5px 16px rgba(80,60,200,.24), inset 0 1px 0 rgba(255,255,255,.9); }
    .brand-mark-v3 img { width:27px; height:27px; object-fit:contain; display:block; }
    .brand-info { position:relative; z-index:1; min-width:0; }
    .brand-title-v3 { font-size:1.12rem; font-weight:680; letter-spacing:-.015em; color:#F0F5FF;
                      display:flex; align-items:baseline; gap:7px; white-space:nowrap; }
    .brand-title-v3 .sep { color:#4F8EF7; font-weight:700; }
    .brand-sub-v3 { margin-top:5px; font-size:.74rem; color:#93A2B8; letter-spacing:.02em;
                    display:flex; align-items:center; gap:7px; flex-wrap:wrap; }
    .brand-online { width:5px; height:5px; border-radius:50%; background:#12A594;
                    box-shadow:0 0 8px rgba(18,165,148,.65); flex-shrink:0; }
    .brand-divider { width:1px; height:11px; background:#3A4557; margin:0 2px; }

    /* 指标卡片 */
    .kpi-grid { display:grid; grid-template-columns: repeat(auto-fit, minmax(150px,1fr)); gap:12px; margin: 14px 0 22px; }
    .kpi { background:#161B25; border:1px solid #242B38; border-radius:12px; padding:15px 16px; position:relative; overflow:hidden; }
    .kpi::before { content:''; position:absolute; left:0; top:0; bottom:0; width:3px; background:var(--kpi-accent,#4F8EF7); }
    .kpi-label { font-size:.76rem; color:#8B98A9; letter-spacing:.02em; }
    .kpi-value { font-size:1.55rem; font-weight:650; letter-spacing:-.02em; margin:6px 0 2px; font-variant-numeric: tabular-nums; }
    .kpi-delta { font-size:.76rem; font-weight:500; }
    .up { color:#E5484D; } .down { color:#30A46C; } .flat { color:#8B98A9; }

    /* 公司名片 */
    .co-card { position:relative; background:linear-gradient(135deg,#161B25,#121722);
               border:1px solid #2A3444; border-radius:14px; padding:20px 22px; margin:14px 0 18px; overflow:hidden; }
    .co-card::before { content:''; position:absolute; left:0; top:0; bottom:0; width:3px;
                       background:linear-gradient(180deg,#4F8EF7,#8B5CF6); }
    .co-head { display:flex; align-items:flex-start; justify-content:space-between; gap:14px; flex-wrap:wrap; }
    .co-name { font-size:1.2rem; font-weight:680; color:#F0F5FF; letter-spacing:-.01em; }
    .co-code { font-size:.8rem; color:#8B98A9; margin-top:4px; font-variant-numeric:tabular-nums; }
    .co-tags { display:flex; gap:6px; flex-wrap:wrap; }
    .co-tag { padding:4px 10px; border-radius:20px; font-size:.72rem;
              background:rgba(79,142,247,.12); color:#8FB8FF; border:1px solid rgba(79,142,247,.25); }
    .co-tag.purple { background:rgba(139,92,246,.12); color:#B79BFF; border-color:rgba(139,92,246,.25); }
    .co-desc { margin-top:15px; font-size:.9rem; line-height:1.85; color:#C9D4E2; }
    .co-label { font-size:.75rem; color:#8B98A9; letter-spacing:.04em; margin:16px 0 8px; font-weight:600; }
    .co-meta { display:grid; grid-template-columns:repeat(auto-fit,minmax(130px,1fr)); gap:10px; }
    .co-meta-item { background:#121722; border:1px solid #242B38; border-radius:9px; padding:10px 12px; }
    .co-meta-k { font-size:.7rem; color:#8B98A9; }
    .co-meta-v { font-size:.88rem; color:#E6EDF3; margin-top:4px; font-weight:550; word-break:break-all; }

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

    /* 响应式表格：PC 表格 / 手机折叠卡片（同一份数据，CSS 切换） */
    .rt { margin: 10px 0 16px; }
    .rt-table { width:100%; border-collapse:collapse; font-size:.83rem; }
    .rt-table th { background:#1A202C; color:#8B98A9; font-weight:550; text-align:left;
                   padding:9px 12px; border-bottom:1px solid #242B38; white-space:nowrap; }
    .rt-table td { padding:8px 12px; border-bottom:1px solid #202633; color:#C9D4E2; }
    .rt-table tbody tr:hover { background:rgba(79,142,247,.05); }
    .rt-table td.rt-num { text-align:right; font-variant-numeric:tabular-nums; }
    .rt-cards { display:none; }
    .rt-card { background:#161B25; border:1px solid #242B38; border-radius:10px; margin-bottom:8px; overflow:hidden; }
    .rt-card summary { list-style:none; cursor:pointer; padding:12px 14px; display:flex;
                       justify-content:space-between; align-items:center; gap:10px;
                       font-size:.9rem; font-weight:550; color:#E6EDF3; }
    .rt-card summary::-webkit-details-marker { display:none; }
    .rt-card summary::after { content:'▾'; color:#8B98A9; font-size:.78rem; transition:transform .16s; }
    .rt-card[open] summary::after { transform:rotate(180deg); }
    .rt-card-body { padding:2px 14px 10px; border-top:1px solid #242B38; }
    .rt-field { display:flex; justify-content:space-between; align-items:flex-start; gap:14px;
                padding:8px 0; border-bottom:1px dashed #242B38; font-size:.84rem; }
    .rt-field:last-child { border-bottom:none; }
    .rt-key { color:#8B98A9; flex-shrink:0; }
    .rt-val { color:#E6EDF3; text-align:right; word-break:break-word; font-variant-numeric:tabular-nums; }
    .rt-more { font-size:.75rem; color:#8B98A9; text-align:center; padding:6px 0 10px; }

    /* 按钮微调 */
    .stButton>button { border-radius:8px; font-weight:550; }

    /* ================= 移动端响应式 ================= */
    @media (max-width: 768px) {
      /* 主内容区内边距收紧 */
      /* 顶部留出 Streamlit 工具栏（约 60px）高度，避免品牌卡被压住 */
      .block-container { padding: 3.8rem 1.1rem 4rem !important; max-width: 100% !important; }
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
      /* 响应式表格：宽表转为可点开的折叠卡片，消除横向滑动 */
      .rt-table { display: none !important; }
      .rt-cards { display: block !important; }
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
      /* 品牌条：更紧凑，副标题允许换行，图标不被挤压 */
      .brand-v3 { padding: 11px 13px !important; margin-bottom: 16px !important;
                  gap: 11px !important; border-radius: 12px !important; }
      .brand-mark-v3 { width: 36px !important; height: 36px !important; border-radius: 9px !important; }
      .brand-mark-v3 img { width: 23px !important; height: 23px !important; }
      .brand-title-v3 { font-size: .98rem !important; gap: 5px !important; }
      .brand-sub-v3 { font-size: .68rem !important; gap: 5px !important; line-height: 1.4 !important; }
      /* 公司名片 */
      .co-card { padding: 15px 16px !important; border-radius: 12px !important; }
      .co-name { font-size: 1.05rem !important; }
      .co-desc { font-size: .86rem !important; line-height: 1.75 !important; }
      .co-meta { grid-template-columns: repeat(2, minmax(0,1fr)) !important; gap: 8px !important; }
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


def logo_data_uri() -> str:
    """著作人 logo 的 base64 data URI（SVG 矢量图，任意尺寸清晰），供品牌条与页脚复用。"""
    import base64
    from pathlib import Path
    assets = Path(__file__).parent / "assets"
    svg = assets / "hollandly_logo.svg"
    if svg.exists():
        return "data:image/svg+xml;base64," + base64.b64encode(svg.read_bytes()).decode("ascii")
    png = assets / "hollandly_logo.png"
    if png.exists():
        return "data:image/png;base64," + base64.b64encode(png.read_bytes()).decode("ascii")
    return ""


def brand():
    """顶部品牌卡：著作人 logo + 精致排版。

    样式全部内联，避免云端 Streamlit 版本差异导致全局 CSS 注入失效时版式崩掉。
    """
    import streamlit as st
    logo = logo_data_uri()
    mark = (f'<img src="{logo}" alt="hollandly logo" '
            f'style="width:27px;height:27px;object-fit:contain;display:block">' if logo else
            '<span style="font-size:1.2rem;font-weight:700;color:#fff">H</span>')
    st.markdown(f"""
    <div class="brand-v3" style="position:relative;display:flex;align-items:center;gap:14px;
         padding:14px 18px;margin-bottom:22px;border-radius:14px;overflow:hidden;
         border:1px solid rgba(79,142,247,.20);
         background:linear-gradient(110deg,rgba(79,142,247,.11) 0%,rgba(139,92,246,.07) 46%,rgba(22,27,37,.28) 100%)">
      <div style="position:absolute;left:0;top:0;bottom:0;width:3px;
                  background:linear-gradient(180deg,#4F8EF7,#8B5CF6)"></div>
      <div class="brand-mark-v3" style="position:relative;width:42px;height:42px;flex-shrink:0;
           border-radius:11px;display:flex;align-items:center;justify-content:center;
           background:linear-gradient(135deg,#F7F9FF 0%,#E6EBFF 100%);
           border:1px solid rgba(90,70,220,.22);
           box-shadow:0 5px 16px rgba(80,60,200,.24)">{mark}</div>
      <div style="position:relative;min-width:0">
        <div style="font-size:1.12rem;font-weight:680;letter-spacing:-.015em;color:#F0F5FF;
                    white-space:nowrap">FinScope <span style="color:#4F8EF7;font-weight:700">·</span> 财报分析系统</div>
        <div style="margin-top:5px;font-size:.74rem;color:#93A2B8;letter-spacing:.02em;
                    display:flex;align-items:center;gap:7px;flex-wrap:wrap">
          <span style="width:5px;height:5px;border-radius:50%;background:#12A594;flex-shrink:0"></span>
          <span>A股 · 港股 · 自有财务</span>
          <span style="width:1px;height:11px;background:#3A4557;margin:0 2px"></span>
          <span>本地研究终端</span>
        </div>
      </div>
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


def company_card(profile: dict, *, max_chars: int = 320):
    """公司名片：先讲清楚这家公司是干什么的，再看财务数据。"""
    import streamlit as st

    if not profile:
        return
    esc = lambda v: _html.escape(str(v or ""), quote=True)
    name = esc(profile.get("name") or profile.get("entity_id"))
    code = esc(profile.get("entity_id"))
    market = {"a_share": "A 股", "hk_share": "港股", "internal": "自有财务"}.get(
        profile.get("market"), profile.get("market", ""))
    industry = esc(profile.get("industry"))

    tags = [f'<span class="co-tag">{esc(market)}</span>']
    if industry:
        tags.append(f'<span class="co-tag purple">{industry}</span>')

    summary = str(profile.get("summary") or profile.get("business") or "").strip()
    if len(summary) > max_chars:
        summary = summary[:max_chars].rstrip("，。、,;；") + "……"
    desc = (f'<div class="co-label">这家公司是做什么的</div>'
            f'<div class="co-desc">{esc(summary)}</div>') if summary else ""

    metas = [
        ("上市 / 成立", profile.get("listed_at")),
        ("负责人", profile.get("chairman")),
        ("员工人数", profile.get("employees")),
        ("官方网站", profile.get("website")),
    ]
    meta_html = "".join(
        f'<div class="co-meta-item"><div class="co-meta-k">{esc(k)}</div>'
        f'<div class="co-meta-v">{esc(v) if v else "—"}</div></div>'
        for k, v in metas if v
    )
    meta_block = f'<div class="co-label">基本档案</div><div class="co-meta">{meta_html}</div>' if meta_html else ""

    st.markdown(f'''<div class="co-card">
      <div class="co-head">
        <div><div class="co-name">{name}</div><div class="co-code">代码 {code}</div></div>
        <div class="co-tags">{''.join(tags)}</div>
      </div>{desc}{meta_block}</div>''', unsafe_allow_html=True)


def responsive_table(df, *, title_col: str | None = None, max_rows: int = 300,
                     key: str = "rt", download_name: str | None = None):
    """响应式表格：PC 端显示原表格，手机端（≤768px）自动变成可点开的折叠卡片。

    - 每行卡片以「标签：值」纵向排列，无需横向滑动。
    - 同一份数据渲染两次，由 CSS 控制显隐，不依赖 JS 回传视口宽度。
    - 若 DataFrame 带业务索引（如 set_index("科目")），索引会自动还原为第一列。

    参数：
        df: 要展示的 DataFrame（建议由调用方先格式化好字符串）。
        title_col: 手机卡片的标题列，默认第一列。
        max_rows: 手机端最多渲染的卡片数，超出部分提示下载。
        key: 生成 details 分组名，同一表格传唯一值。
        download_name: 传入后额外渲染 CSV 下载按钮。
    """
    import streamlit as st

    if df is None or len(df) == 0:
        st.caption("暂无数据")
        return

    d = df.copy()
    if not isinstance(d.index, pd.RangeIndex) or d.index.name:
        d = d.reset_index()
    cols = [str(c) for c in d.columns]
    if not cols:
        st.caption("暂无数据")
        return

    title = title_col if title_col in cols else cols[0]

    def esc(v) -> str:
        if v is None:
            return "—"
        if isinstance(v, float) and v != v:
            return "—"
        return _html.escape(str(v), quote=True)

    # 数字列识别：用于 PC 端右对齐。已格式化为 "1.2亿" / "12.3%" 的字符串也识别。
    num_pat = _re_tbl.compile(r"^[+-]?[\d,]+(?:\.\d+)?(?:%|亿|万|倍|天|次|元)?$")
    def is_num_col(c) -> bool:
        vals = [str(x).strip() for x in d[c].tolist()
                if x is not None and str(x).strip() not in ("", "—", "nan", "NaN", "None")]
        if not vals:
            return False
        return sum(bool(num_pat.match(v)) for v in vals) / len(vals) >= 0.6
    num_cols = {c: is_num_col(c) for c in cols}

    total = len(d)
    shown = d.head(max_rows)

    # PC 端：普通表格
    head = "".join(f"<th>{esc(c)}</th>" for c in cols)
    body = []
    for _, r in shown.iterrows():
        tds = []
        for c in cols:
            cls = " class='rt-num'" if num_cols[c] else ""
            tds.append(f"<td{cls}>{esc(r[c])}</td>")
        body.append(f"<tr>{''.join(tds)}</tr>")
    table_html = f"<table class='rt-table'><thead><tr>{head}</tr></thead><tbody>{''.join(body)}</tbody></table>"

    # 手机端：每行一个可展开卡片
    uid = _re_tbl.sub(r"[^A-Za-z0-9_-]", "", key) or "rt"
    cards = []
    for _, r in shown.iterrows():
        fields = "".join(
            f"<div class='rt-field'><span class='rt-key'>{esc(c)}</span>"
            f"<span class='rt-val'>{esc(r[c])}</span></div>"
            for c in cols if c != title
        )
        cards.append(
            f"<details class='rt-card' name='rt-{uid}'>"
            f"<summary><span class='rt-card-title'>{esc(r[title])}</span></summary>"
            f"<div class='rt-card-body'>{fields}</div></details>"
        )
    more = (f"<div class='rt-more'>仅显示前 {max_rows} 条（共 {total} 条），完整数据请下载</div>"
            if total > max_rows else "")

    st.markdown(
        f"<div class='rt'>{table_html}<div class='rt-cards'>{''.join(cards)}{more}</div></div>",
        unsafe_allow_html=True,
    )

    if download_name:
        st.download_button("下载完整 CSV", d.to_csv(index=False).encode("utf-8-sig"),
                           file_name=download_name, use_container_width=True)
