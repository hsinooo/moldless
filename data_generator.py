"""
產生模擬的室內溫濕度資料
- 4 個位置：臥室衣櫃、玄關鞋櫃、浴室牆面、客廳牆角
- 過去 30 天，每 10 分鐘一筆
- 輸出到 data/sensor_data.csv
"""
from pathlib import Path

import numpy as np
import pandas as pd

np.random.seed(42)  # 固定亂數，每次產生的資料都一樣，方便測試

DAYS = 30
FREQ = "10min"

# 每個位置的「基本濕度」與「基本溫度」：衣櫃、鞋櫃通風差，濕度偏高
LOCATIONS = {
    "臥室衣櫃": {"base_rh": 66, "base_temp": 24},
    "玄關鞋櫃": {"base_rh": 64, "base_temp": 23},
    "浴室牆面": {"base_rh": 62, "base_temp": 25},
    "客廳牆角": {"base_rh": 56, "base_temp": 25},
}


def make_rain_days(n_days):
    """隨機產生「連續下雨」的日子（模擬梅雨、鋒面），回傳每天是否下雨"""
    rain = np.zeros(n_days, dtype=bool)
    day = 0
    while day < n_days:
        if np.random.rand() < 0.15:            # 15% 機率開始一段雨天
            length = np.random.randint(2, 5)   # 連續下 2～4 天
            rain[day:day + length] = True
            day += length
        else:
            day += 1
    return rain


def generate():
    end = pd.Timestamp.now().floor("10min")
    times = pd.date_range(end=end, periods=DAYS * 24 * 6, freq=FREQ)
    rain_days = make_rain_days(DAYS + 1)
    day_index = (times.normalize() - times[0].normalize()).days

    rows = []
    for name, cfg in LOCATIONS.items():
        hour = times.hour + times.minute / 60

        # 1. 一天中的變化：清晨濕度高、下午較低
        daily = 4 * np.cos((hour - 5) / 24 * 2 * np.pi)

        # 2. 下雨天濕度上升，而且雨下越久越潮（累積效果）
        streak = 0
        streak_by_day = []
        for is_rain in rain_days:
            streak = min(streak + 1, 3) if is_rain else max(streak - 1, 0)
            streak_by_day.append(streak)
        rain_effect = np.array([streak_by_day[d] for d in day_index]) * 5

        # 3. 浴室：每天晚上 21:00～21:30 洗澡，濕度飆高後慢慢下降
        shower = np.zeros(len(times))
        if name == "浴室牆面":
            minutes_after = ((hour - 21) % 24) * 60
            shower = np.where(minutes_after < 30, 25,
                              25 * np.exp(-(minutes_after - 30) / 60))
            shower = np.where(minutes_after < 300, shower, 0)

        # 4. 隨機雜訊（感測器誤差）
        noise = np.random.normal(0, 1.5, len(times))

        humidity = cfg["base_rh"] + daily + rain_effect + shower + noise
        humidity = np.clip(humidity, 35, 99)

        temp = (cfg["base_temp"]
                - 2 * np.cos((hour - 4) / 24 * 2 * np.pi)
                + np.random.normal(0, 0.3, len(times)))

        rows.append(pd.DataFrame({
            "time": times,
            "location": name,
            "temperature": temp.round(1),
            "humidity": humidity.round(1),
        }))

    df = pd.concat(rows, ignore_index=True)
    Path("data").mkdir(exist_ok=True)
    df.to_csv("data/sensor_data.csv", index=False, encoding="utf-8-sig")
    print(f"已產生 {len(df)} 筆資料，存到 data/sensor_data.csv")
    print(df.groupby("location")["humidity"].describe().round(1))


if __name__ == "__main__":
    generate()