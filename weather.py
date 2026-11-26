"""
天氣預報
目前先用「模擬預報」，等拿到中央氣象署 API 授權碼後，
再把 get_forecast() 換成真的 API 資料。
"""
import numpy as np
import pandas as pd


def get_forecast(start_date, days=7):
    """
    回傳未來 days 天的天氣預報（模擬）
    欄位：date, weather, rain_prob（降雨機率 %）, outdoor_rh（室外濕度 %）, temp（°C）
    同一個起始日期，每次產生的預報都一樣。
    """
    seed = int(pd.Timestamp(start_date).strftime("%Y%m%d"))
    rng = np.random.default_rng(seed)

    rows = []
    rainy = rng.random() < 0.4
    for i in range(1, days + 1):
        # 天氣有「延續性」：今天下雨，明天比較可能也下雨
        rainy = rng.random() < (0.65 if rainy else 0.3)
        rain_prob = int(rng.integers(60, 95) if rainy else rng.integers(0, 40))
        rows.append({
            "date": pd.Timestamp(start_date) + pd.Timedelta(days=i),
            "weather": "雨" if rain_prob >= 60 else ("多雲" if rain_prob >= 30 else "晴"),
            "rain_prob": rain_prob,
            "outdoor_rh": int(rng.integers(82, 95) if rainy else rng.integers(60, 78)),
            "temp": int(rng.integers(18, 26)),
        })
    return pd.DataFrame(rows)