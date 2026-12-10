"""
發霉風險計算
概念（參考 VTT 黴菌生長模型的簡化版）：
發霉不是「濕度一高就發生」，而是「高濕度持續多久」。
所以我們看最近 72 小時裡，濕度偏高的時間累積了多少。
"""
import pandas as pd

WINDOW_HOURS = 72      # 看最近 72 小時（3 天）
HIGH_RH = 80           # 濕度 ≥ 80%：黴菌很容易生長
MID_RH = 70            # 濕度 70～80%：黴菌會慢慢生長


def risk_level(score):
    """把 0～100 的風險分數轉成 高／中／低"""
    if score >= 50:
        return "高"
    if score >= 25:
        return "中"
    return "低"


def calc_risk(df):
    """
    輸入：感測資料（time, location, temperature, humidity）
    輸出：每個位置一列，包含目前溫濕度、高濕時數、風險分數、風險等級
    """
    end = df["time"].max()
    recent = df[df["time"] > end - pd.Timedelta(hours=WINDOW_HOURS)]

    results = []
    for location, g in recent.groupby("location"):
        hours_per_row = 10 / 60  # 每筆資料代表 10 分鐘
        high_hours = (g["humidity"] >= HIGH_RH).sum() * hours_per_row
        mid_hours = ((g["humidity"] >= MID_RH) & (g["humidity"] < HIGH_RH)).sum() * hours_per_row

        # 高濕時數算 1 倍、中濕時數算 0.4 倍，換算成 0～100 分
        score = (high_hours * 1.0 + mid_hours * 0.4) / WINDOW_HOURS * 100
        score = min(round(score), 100)

        latest = g.sort_values("time").iloc[-1]
        results.append({
            "位置": location,
            "目前濕度 (%)": latest["humidity"],
            "目前溫度 (°C)": latest["temperature"],
            "近 72 小時高濕時數": round(high_hours, 1),
            "風險分數": score,
            "風險等級": risk_level(score),
        })

    return pd.DataFrame(results).sort_values("風險分數", ascending=False)


if __name__ == "__main__":
    from data_generator import load_sensor_data
    data = load_sensor_data()
    print(calc_risk(data).to_string(index=False))
