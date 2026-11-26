import pandas as pd
import plotly.express as px
import streamlit as st

from advice import make_advice, predict_risk
from risk import calc_risk
from weather import get_forecast

st.set_page_config(page_title="霉不了", page_icon="🍄", layout="wide")
st.title("霉不了：AI 居家防霉預警")

df = pd.read_csv("data/sensor_data.csv", parse_dates=["time"])

# 讓使用者選「現在」是哪一天（展示用：可以回到過去任一天看當時的風險）
dates = sorted(df["time"].dt.date.unique())[3:]
now_date = st.select_slider("選擇查看日期（展示用）", options=dates, value=dates[-1])
now = pd.Timestamp(now_date) + pd.Timedelta(hours=23, minutes=50)
data_now = df[df["time"] <= now]

# 先把三頁都會用到的資料算好
risk = calc_risk(data_now)
forecast = get_forecast(now_date)
future = predict_risk(risk, forecast)
tips, need_dehumidifier = make_advice(risk, future, forecast)

icons = {"高": "🔴", "中": "🟡", "低": "🟢"}
weather_icons = {"雨": "🌧️", "多雲": "⛅", "晴": "☀️"}

tab1, tab2, tab3 = st.tabs(["🏠 風險總覽", "🌦️ 天氣預警", "💡 建議與除濕機"])

# ==================== 第 1 頁：風險總覽 ====================
with tab1:
    st.subheader("各角落目前的發霉風險")
    cols = st.columns(len(risk))
    for col, (_, r) in zip(cols, risk.iterrows()):
        col.metric(label=f"{icons[r['風險等級']]} {r['位置']}",
                   value=f"{r['風險分數']} 分（{r['風險等級']}）")
        col.caption(f"目前濕度 {r['目前濕度 (%)']}%　溫度 {r['目前溫度 (°C)']}°C")

    st.dataframe(risk, hide_index=True, width="stretch")

    st.subheader("最近 7 天濕度變化")
    last7 = data_now[data_now["time"] > now - pd.Timedelta(days=7)]
    fig = px.line(last7, x="time", y="humidity", color="location",
                  labels={"time": "時間", "humidity": "相對濕度 (%)", "location": "位置"})
    fig.add_hline(y=80, line_dash="dash", line_color="red", annotation_text="80% 高風險")
    fig.add_hline(y=70, line_dash="dot", line_color="orange", annotation_text="70% 注意")
    st.plotly_chart(fig, width="stretch")

# ==================== 第 2 頁：天氣預警 ====================
with tab2:
    st.subheader("未來 7 天天氣預報")
    st.caption("目前為模擬預報，之後會換成中央氣象署開放資料。")
    cols = st.columns(len(forecast))
    for col, (_, f) in zip(cols, forecast.iterrows()):
        col.markdown(f"**{f['date'].strftime('%m/%d')}**")
        col.markdown(f"### {weather_icons[f['weather']]}")
        col.caption(f"降雨 {f['rain_prob']}%\n\n濕度 {f['outdoor_rh']}%\n\n{f['temp']}°C")

    st.subheader("未來 3 天預測風險")
    fig2 = px.line(future, x="日期", y="預測風險分數", color="位置", markers=True,
                   range_y=[0, 100])
    fig2.add_hline(y=50, line_dash="dash", line_color="red", annotation_text="高風險")
    fig2.add_hline(y=25, line_dash="dot", line_color="orange", annotation_text="中風險")
    st.plotly_chart(fig2, width="stretch")

    high_soon = future.query("預測等級 == '高'")
    if len(high_soon) > 0:
        first = high_soon.iloc[0]
        st.error(f"⚠️ 預警：{first['位置']} 預計在 {first['日期']} 達到高風險！")
    else:
        st.success("未來 3 天沒有角落會達到高風險。")

# ==================== 第 3 頁：建議與除濕機 ====================
with tab3:
    st.subheader("防霉建議")
    for t in tips:
        st.info(t)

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