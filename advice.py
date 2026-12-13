"""
預測未來風險 + 產生防霉建議
"""
import pandas as pd

from risk import risk_level


def day_adjust(f):
    """
    依照一天的天氣預報，算出這一天風險分數要加減多少（漸進式）：
    - 室外濕度：以 75% 為基準，每高 1% 加 0.8 分、每低 1% 減 0.8 分
    - 降雨機率：超過 30% 的部分，每 1% 加 0.25 分（例如 70% → +10、90% → +15）
      氣象署沒有給降雨機率、但天氣描述有「雨」的日子，加 5 分
    - 晴天：再減 3 分（日照讓室內比較容易變乾）
    """
    delta = (f["outdoor_rh"] - 75) * 0.8
    rain = f["rain_prob"]
    if rain == rain:                      # 有降雨機率（不是空值）
        delta += max(rain - 30, 0) * 0.25
    elif f["weather"] == "雨":
        delta += 5
    if f["weather"] == "晴":
        delta -= 3
    return delta


def predict_risk(risk_df, forecast, start_label="今天"):
    """
    推估未來 3 天每個角落的風險分數。
    第一個點是「起點」（目前的分數），之後每天依天氣預報加減，最低 0、最高 100。
    """
    rows = []
    for _, r in risk_df.iterrows():
        score = float(r["風險分數"])
        rows.append({"位置": r["位置"], "日期": start_label, "預測風險分數": round(score),
                     "預測等級": risk_level(round(score)), "起點": True})
        for _, f in forecast.head(3).iterrows():
            score = max(0.0, min(100.0, score + day_adjust(f)))
            rows.append({
                "位置": r["位置"],
                "日期": f["date"].strftime("%m/%d"),
                "預測風險分數": round(score),
                "預測等級": risk_level(round(score)),
                "起點": False,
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

    future_only = future_df[~future_df["起點"]]
    worst_future = future_only.sort_values("預測風險分數", ascending=False).iloc[0]
    for _, r in risk_df.iterrows():
        name = r["位置"]
        future_max = future_only.query("位置 == @name")["預測風險分數"].max()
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
