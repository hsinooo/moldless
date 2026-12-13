import io

import pandas as pd
import plotly.express as px
import streamlit as st

from advice import make_advice, predict_risk
from data_generator import PLACE_TYPES, add_device, delete_device, load_devices, load_sensor_data, now_taipei
from risk import calc_risk
from ui import hero, load_css, risk_cards, risk_legend, weather_cards
from weather import CITY_DATASETS, fetch_cwa_city, get_forecast, list_towns, parse_cwa, to_daily

st.set_page_config(page_title="AI 居家防霉預警系統", page_icon="💧", layout="wide")
load_css()
hero("AI 居家防霉預警系統", "結合室內感測與天氣預報，在發霉之前提醒你")


def spacer(height=32):
    """在區塊之間留一段空白"""
    st.markdown(f'<div style="height:{height}px"></div>', unsafe_allow_html=True)


# 室內溫濕度：模擬資料，每次打開都產生「到現在為止的最近 30 天」，會跟著時間往前走
@st.cache_data(ttl=600)  # 10 分鐘內重複打開不用重算
def load_data(devices_csv_text, end):
    devices = pd.read_csv(io.StringIO(devices_csv_text))
    return load_sensor_data(devices, end)


devices_now = load_devices()
df = load_data(devices_now.to_csv(index=False), now_taipei().floor("10min"))

# 讓使用者選「現在」是哪一天（展示用：可以回到過去任一天看當時的風險）
dates = sorted(df["time"].dt.date.unique())[3:]
now_date = st.select_slider("選擇查看日期（展示用）", options=dates, value=dates[-1])
is_today = now_date == dates[-1]
now = df["time"].max() if is_today else pd.Timestamp(now_date) + pd.Timedelta(hours=23, minutes=50)
data_now = df[df["time"] <= now]

# ---- 天氣預報：有授權碼就用氣象署真實預報，否則用模擬預報 ----
@st.cache_data(ttl=3600)  # 同一個縣市 1 小時內只抓一次，不會一直呼叫 API
def load_city(api_key, city):
    return fetch_cwa_city(api_key, city)


try:
    api_key = st.secrets["CWA_API_KEY"]
except Exception:
    api_key = None

use_real = st.toggle("使用中央氣象署即時預報", value=api_key is not None,
                     disabled=api_key is None)
weather_source = "模擬預報"
forecast = get_forecast(now_date)
if api_key is not None:
    # 注意：這一區的元件數量要固定（開關打開或關掉都一樣），
    # 不然下面的分頁會被重新建立，跳回第一頁「風險總覽」
    c1, c2 = st.columns(2)
    msg_box = st.container()   # 放提示訊息的固定位置
    city = c1.selectbox("縣市", list(CITY_DATASETS), index=list(CITY_DATASETS).index("新北市"),
                        key="city", disabled=not use_real)
    try:
        city_data = load_city(api_key, city)
        towns = list_towns(city_data)
        default = towns.index("新莊區") if "新莊區" in towns else 0
        town = c2.selectbox("鄉鎮區", towns, index=default, key=f"town_{city}", disabled=not use_real)
        if not use_real:
            pass
        elif not is_today:
            # 氣象署只有「從今天開始」的預報，查不到過去某一天當時的預報
            msg_box.info("目前查看的是過去的日期，氣象署只提供今天起的預報，所以這裡改用模擬預報。把日期拉到最右邊（今天）就會使用真實預報。")
        else:
            real = to_daily(parse_cwa(city_data, town))
            if len(real) >= 3:
                forecast = real
                weather_source = f"中央氣象署開放資料平臺（{city}{town} 鄉鎮天氣預報－未來一週）"
            else:
                msg_box.warning("氣象署資料筆數不足，先改用模擬預報。")
    except Exception:
        c2.selectbox("鄉鎮區", ["—"], disabled=True, key="town_error")
        if use_real:
            # 不把錯誤細節印在網頁上，因為網址裡含有授權碼
            msg_box.warning("氣象署資料暫時抓不到，先改用模擬預報。")

# 先把三頁都會用到的資料算好
risk = calc_risk(data_now)
start_label = "今天" if is_today else f"{now_date:%m/%d}（查看日）"
future = predict_risk(risk, forecast, start_label)

# 每個角落固定一個顏色，所有圖表都一樣，比較不會看錯
PALETTE = ["#2F6FD0", "#8FC1F2", "#E5483B", "#F2A7A0", "#F0A500", "#7C9CC0", "#9B6BD3", "#3BB08F"]
COLOR_MAP = {name: PALETTE[i % len(PALETTE)] for i, name in enumerate(devices_now["name"])}
tips, need_dehumidifier = make_advice(risk, future, forecast)

spacer(16)
TAB_NAMES = ["🏠 風險總覽", "🌦️ 天氣預報", "💡 建議與除濕機", "⚙️ 裝置管理"]
try:
    # 新版 Streamlit 可以給分頁一個 key，切換開關時會記住目前在哪一頁
    tab1, tab2, tab3, tab4 = st.tabs(TAB_NAMES, key="main_tabs")
except TypeError:
    tab1, tab2, tab3, tab4 = st.tabs(TAB_NAMES)

# ==================== 第 1 頁：風險總覽（現在 → 過去 → 未來） ====================
with tab1:
    # ---- 現在 ----
    st.subheader("各角落目前的發霉風險")
    risk_legend()
    risk_cards(risk)

    st.dataframe(risk, hide_index=True, width="stretch")

    # ---- 未來 ----
    spacer()
    st.subheader("未來 3 天發霉風險預測")
    st.caption("每條線是一個感測器。第一個點是目前的分數，之後每天依天氣預報加減：室外濕度越高、降雨機率越高，分數加越多；晴朗乾燥的日子會減分。")

    high_soon = future[~future["起點"]].query("預測等級 == '高'")
    if len(high_soon) > 0:
        # 每個角落列出「最早」達到高風險的那一天
        first_days = high_soon.groupby("位置", sort=False)["日期"].first()
        lines = "\n".join(f"- {loc}：預計 {day} 達到高風險" for loc, day in first_days.items())
        st.error(f"⚠️ 預警：未來 3 天有 {len(first_days)} 個角落會達到高風險\n\n{lines}")
    else:
        st.success("未來 3 天沒有角落會達到高風險。")

    fig2 = px.line(future, x="日期", y="預測風險分數", color="位置", markers=True,
                   color_discrete_map=COLOR_MAP, category_orders={"位置": list(COLOR_MAP)},
                   range_y=[0, 100], labels={"預測風險分數": "發霉風險分數"})
    fig2.add_hline(y=50, line_dash="dash", line_color="red", annotation_text="高風險")
    fig2.add_hline(y=25, line_dash="dot", line_color="orange", annotation_text="中風險")
    st.plotly_chart(fig2, width="stretch")
    st.caption(f"預測用的天氣：{weather_source}（詳細請看「天氣預報」分頁）")

    # ---- 過去 ----
    spacer()
    st.subheader("最近 7 天濕度變化")
    st.caption("每條線是一個感測器量到的相對濕度。目前的風險分數，就是用最近 72 小時的濕度算出來的。")
    last7 = data_now[data_now["time"] > now - pd.Timedelta(days=7)]
    fig = px.line(last7, x="time", y="humidity", color="location", color_discrete_map=COLOR_MAP,
                  category_orders={"location": list(COLOR_MAP)},
                  labels={"time": "時間", "humidity": "相對濕度 (%)", "location": "位置"})
    fig.add_hline(y=80, line_dash="dash", line_color="red", annotation_text="80% 高風險")
    fig.add_hline(y=70, line_dash="dot", line_color="orange", annotation_text="70% 注意")
    st.plotly_chart(fig, width="stretch")

# ==================== 第 2 頁：天氣預報 ====================
with tab2:
    st.subheader("未來 7 天天氣預報")
    st.caption(f"資料來源：{weather_source}")
    weather_cards(forecast)
    st.caption("前 3 天的天氣會用來推算「風險總覽」裡的未來 3 天發霉風險預測。")

# ==================== 第 3 頁：建議與除濕機 ====================
with tab3:
    st.subheader("防霉建議")
    for t in tips:
        st.info(t)

    spacer()
    st.subheader("除濕機控制（模擬）")
    auto = st.toggle("自動模式：依風險自動開關除濕機", value=True)
    if auto:
        if need_dehumidifier:
            st.success("💨 除濕機已自動開啟（偵測到目前或未來 3 天有高風險）")
        else:
            st.write("😴 除濕機待機中（目前風險不高，幫你省電）")
    else:
        on = st.toggle("手動開啟除濕機")
        st.write("💨 除濕機運轉中" if on else "除濕機已關閉")

# ==================== 第 4 頁：裝置管理 ====================
with tab4:
    st.subheader("我的溫濕度感測器")
    st.caption("每台感測器放在家中一個容易發霉的角落。新增後會自動產生模擬資料（展示用）。")
    devices = load_devices()
    st.dataframe(
        devices.rename(columns={"device_id": "裝置編號", "name": "名稱", "type": "放置位置", "added": "新增日期"}),
        hide_index=True, width="stretch",
    )

    spacer()
    col_add, col_del = st.columns(2)

    with col_add:
        st.markdown("**➕ 新增裝置**")
        with st.form("add_device", clear_on_submit=True):
            new_name = st.text_input("裝置名稱", placeholder="例如：小孩房衣櫃")
            new_type = st.selectbox("放置位置", list(PLACE_TYPES))
            if st.form_submit_button("新增", type="primary"):
                if not new_name.strip():
                    st.error("請輸入裝置名稱")
                elif new_name.strip() in devices["name"].values:
                    st.error("已經有同名的裝置了")
                else:
                    add_device(new_name.strip(), new_type)
                    st.toast(f"已新增「{new_name.strip()}」")
                    st.rerun()

    with col_del:
        st.markdown("**🗑️ 刪除裝置**")
        with st.form("delete_device"):
            target = st.selectbox("選擇要刪除的裝置", devices["name"])
            confirm = st.checkbox("我確定要刪除這台裝置和它的所有紀錄")
            if st.form_submit_button("刪除"):
                if len(devices) <= 1:
                    st.error("至少要保留一台裝置")
                elif not confirm:
                    st.error("請先勾選確認")
                else:
                    delete_device(target)
                    st.toast(f"已刪除「{target}」")
                    st.rerun()
