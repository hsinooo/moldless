"""
網頁外觀：卡片樣式
用 HTML + CSS 畫出天氣卡片和風險卡片，讓畫面比較有層次。
"""
import streamlit as st

WEEKDAYS = ["週一", "週二", "週三", "週四", "週五", "週六", "週日"]

# 每種天氣的：圖示、卡片底色、強調色
WEATHER_STYLE = {
    "晴":   ("☀️", "#FFF6DD", "#F0A500"),
    "多雲": ("⛅", "#EEF4FA", "#7C9CC0"),
    "陰":   ("☁️", "#E9EDF1", "#7D8A99"),
    "雨":   ("🌧️", "#E2EFFD", "#2F7BD9"),
}

# 每種風險等級的：底色、強調色
RISK_STYLE = {
    "高": ("#FDECEC", "#E0474C"),
    "中": ("#FFF7E0", "#F2A900"),
    "低": ("#EAF3FD", "#3A8DDE"),
}

CSS = """
<style>
/* 標題：淺灰色橫幅 */
.hero {
    background: #F2F4F7; text-align: center;
    border-radius: 16px; padding: 20px 26px; margin-bottom: 28px;
}
.hero .hero-title { margin: 0; font-size: 2.3rem; font-weight: 700; line-height: 1.3; color: #1F2D3D; }
.hero p { margin: 6px 0 0; color: #4A5A6C; }
/* 分頁按鈕：平均分配整排寬度、字放大，比較好點 */
.stTabs [role="tablist"] { gap: 8px; width: 100%; }
.stTabs [role="tab"] {
    flex: 1; display: flex; justify-content: center; align-items: center;
    padding: 12px 8px; border-radius: 12px 12px 0 0;
    background: #F2F4F7; cursor: pointer;
}
.stTabs [role="tab"] p { font-size: 1.05rem; font-weight: 600; margin: 0; }
.stTabs [role="tab"][aria-selected="true"] { background: #EAF3FD; }
.stTabs [role="tab"]:focus, .stTabs [role="tab"]:focus-visible { outline: none; box-shadow: none; }
/* 分頁按鈕和下面內容之間留空 */
.stTabs [role="tabpanel"] { padding-top: 32px; }
.card-row { display: flex; gap: 12px; flex-wrap: wrap; margin: 8px 0 20px; }
.card {
    flex: 1 1 120px; min-width: 120px;
    border-radius: 16px; padding: 14px 12px;
    box-shadow: 0 2px 8px rgba(31, 45, 61, 0.08);
    border-top: 5px solid var(--accent);
    background: var(--bg);
    text-align: center;
}
.card .date { font-weight: 700; font-size: 1.05rem; color: #1F2D3D; }
.card .weekday { font-size: 0.8rem; color: #6B7A8C; }
.card .icon { font-size: 2.4rem; margin: 6px 0 2px; }
.card .desc { font-size: 0.85rem; color: #1F2D3D; margin-bottom: 8px; min-height: 1.2em; }
.card .temp { font-size: 1.4rem; font-weight: 700; color: var(--accent); }
.card .stat { font-size: 0.8rem; color: #4A5A6C; margin-top: 4px; }
.bar { height: 6px; border-radius: 3px; background: rgba(0,0,0,0.08); margin-top: 3px; overflow: hidden; }
.bar > div { height: 100%; background: var(--accent); }

.risk-card {
    flex: 1 1 180px; border-radius: 16px; padding: 16px 18px;
    background: var(--bg); border-left: 6px solid var(--accent);
    box-shadow: 0 2px 8px rgba(31, 45, 61, 0.08);
}
.risk-card .name { font-weight: 700; color: #1F2D3D; }
.risk-card .score { font-size: 2rem; font-weight: 800; color: var(--accent); line-height: 1.2; }
.risk-card .level { display: inline-block; padding: 2px 10px; border-radius: 999px;
    background: var(--accent); color: white; font-size: 0.8rem; font-weight: 700; }
.risk-card .info { font-size: 0.85rem; color: #4A5A6C; margin-top: 6px; }
</style>
"""


def load_css():
    st.markdown(CSS, unsafe_allow_html=True)


def hero(title, subtitle):
    """頁面最上方的標題橫幅"""
    st.markdown(f'<div class="hero"><div class="hero-title">{title}</div><p>{subtitle}</p></div>',
                unsafe_allow_html=True)


def risk_legend():
    """風險分數的顏色說明"""
    chips = []
    for level, text in [("低", "0～24 分"), ("中", "25～49 分"), ("高", "50～100 分")]:
        bg, accent = RISK_STYLE[level]
        chips.append(
            f'<span style="background:{bg}; border:1.5px solid {accent}; color:{accent}; '
            f'padding:3px 12px; border-radius:999px; font-size:0.85rem; font-weight:700; '
            f'margin-right:8px;">{level}風險：{text}</span>'
        )
    st.markdown(
        '<div style="margin:2px 0 10px;">' + "".join(chips) +
        '<span style="font-size:0.8rem; color:#6B7A8C;">分數依最近 72 小時高濕度累積時數計算</span></div>',
        unsafe_allow_html=True,
    )


def weather_cards(forecast):
    """把天氣預報畫成一排卡片"""
    cards = []
    for _, f in forecast.iterrows():
        icon, bg, accent = WEATHER_STYLE.get(f["weather"], WEATHER_STYLE["多雲"])
        has_rain = f["rain_prob"] == f["rain_prob"]  # 不是空值（NaN）
        rain_text = f"{int(f['rain_prob'])}%" if has_rain else "—（無資料）"
        rain_bar = int(f["rain_prob"]) if has_rain else 0
        cards.append(f"""
<div class="card" style="--bg:{bg}; --accent:{accent};">
  <div class="date">{f['date'].strftime('%m/%d')}</div>
  <div class="weekday">{WEEKDAYS[f['date'].weekday()]}</div>
  <div class="icon">{icon}</div>
  <div class="desc">{f['weather_text']}</div>
  <div class="temp">{f['temp']}°C</div>
  <div class="stat">降雨 {rain_text}</div>
  <div class="bar"><div style="width:{rain_bar}%"></div></div>
  <div class="stat">濕度 {f['outdoor_rh']}%</div>
  <div class="bar"><div style="width:{f['outdoor_rh']}%"></div></div>
</div>""")
    st.markdown(f'<div class="card-row">{"".join(cards)}</div>', unsafe_allow_html=True)


def risk_cards(risk):
    """把各角落的風險畫成一排卡片"""
    cards = []
    for _, r in risk.iterrows():
        bg, accent = RISK_STYLE[r["風險等級"]]
        cards.append(f"""
<div class="risk-card" style="--bg:{bg}; --accent:{accent};">
  <div class="name">{r['位置']}</div>
  <div class="score">{r['風險分數']}<span style="font-size:1rem"> 分</span></div>
  <span class="level">{r['風險等級']}風險</span>
  <div class="info">濕度 {r['目前濕度 (%)']}%　溫度 {r['目前溫度 (°C)']}°C</div>
</div>""")
    st.markdown(f'<div class="card-row">{"".join(cards)}</div>', unsafe_allow_html=True)
