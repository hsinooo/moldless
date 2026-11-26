"""
預測未來風險 + 產生防霉建議
"""
import pandas as pd

from risk import risk_level


def predict_risk(risk_df, forecast):
    """
    用天氣預報推估未來 3 天的風險：
    - 降雨機率 ≥ 60% 或室外濕度 ≥ 85%：當天風險 +15 分
    - 晴天且室外濕度 < 70%：當天風險 −10 分
    每個位置從「目前分數」開始累加，最低 0、最高 100。
    """
    rows = []
    for _, r in risk_df.iterrows():
        score = r["風險分數"]
        for _, f in forecast.head(3).iterrows():
            if f["rain_prob"] >= 60 or f["outdoor_rh"] >= 85:
                score += 15
            elif f["weather"] == "晴" and f["outdoor_rh"] < 70:
                score -= 10
            score = max(0, min(100, score))
            rows.append({
                "位置": r["位置"],
                "日期": f["date"].strftime("%m/%d"),
                "預測風險分數": score,
                "預測等級": risk_level(score),
            })
    return pd.DataFrame(rows)


def make_advice(risk_df, future_df, forecast):
    """根據目前風險、未來風險和天氣，產生白話建議"""
    tips = []

    rain_days = forecast.head(3).query("rain_prob >= 60")
    if len(rain_days) >= 2:
        tips.append(f"🌧️ 未來 3 天有 {len(rain_days)} 天會下雨，室內濕度會一天比一天高，建議提早開除濕機。")

    sunny = forecast.head(3).query("weather == '晴' and outdoor_rh < 70")
    if len(sunny) > 0:
        day = sunny.iloc[0]["date"].strftime("%m/%d")
        tips.append(f"☀️ {day} 天氣晴、室外比較乾，適合開窗通風、把衣櫃門打開透氣。")

    worst_future = future_df.sort_values("預測風險分數", ascending=False).iloc[0]
    for _, r in risk_df.iterrows():
        name = r["位置"]
        future_max = future_df.query("位置 == @name")["預測風險分數"].max()
        if r["風險等級"] == "高" or future_max >= 50:
            if "衣櫃" in name:
                tips.append(f"👕 {name}風險偏高：放除濕盒、衣服不要塞太滿，收納前確認完全乾燥。")
            elif "鞋櫃" in name:
                tips.append(f"👟 {name}風險偏高：鞋子穿完先放外面晾乾再收，可以放竹炭包或乾燥劑。")
            elif "浴室" in name:
                tips.append(f"🚿 {name}風險偏高：洗完澡開抽風機至少 1 小時，牆面水珠用刮刀刮掉。")
            else:
                tips.append(f"🏠 {name}風險偏高：家具離牆 5 公分以上，讓空氣可以流通。")

    if not tips:
        tips.append("✅ 目前各角落狀況良好，維持現在的習慣就可以了！")

    need_dehumidifier = (risk_df["風險等級"] == "高").any() or worst_future["預測風險分數"] >= 50
    return tips, need_dehumidifier