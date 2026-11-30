"""
產生模擬的室內溫濕度資料
- 裝置清單存在 data/devices.csv
- 每台裝置過去 30 天、每 10 分鐘一筆，存在 data/sensor_data.csv
- 也提供「新增裝置」「刪除裝置」用的函式，給網頁的裝置管理頁使用
"""
import zlib
from pathlib import Path

import numpy as np
import pandas as pd

DATA_DIR = Path("data")
DEVICES_CSV = DATA_DIR / "devices.csv"
SENSOR_CSV = DATA_DIR / "sensor_data.csv"

DAYS = 30
FREQ = "10min"

# 放置位置的類型 → 基本濕度、基本溫度（衣櫃、鞋櫃通風差，濕度偏高）
PLACE_TYPES = {
    "衣櫃":   {"base_rh": 66, "base_temp": 24},
    "鞋櫃":   {"base_rh": 64, "base_temp": 23},
    "浴室":   {"base_rh": 62, "base_temp": 25},
    "牆角":   {"base_rh": 56, "base_temp": 25},
    "儲藏室": {"base_rh": 68, "base_temp": 22},
    "其他":   {"base_rh": 60, "base_temp": 24},
}

# 一開始預設的 4 台裝置
DEFAULT_DEVICES = [
    ("臥室衣櫃", "衣櫃"),
    ("玄關鞋櫃", "鞋櫃"),
    ("浴室牆面", "浴室"),
    ("客廳牆角", "牆角"),
]


def make_rain_days(n_days):
    """隨機產生「連續下雨」的日子（模擬梅雨、鋒面），回傳每天是否下雨。
    固定亂數種子，所以每台裝置遇到的下雨天都一樣。"""
    rng = np.random.default_rng(42)
    rain = np.zeros(n_days, dtype=bool)
    day = 0
    while day < n_days:
        if rng.random() < 0.15:                # 15% 機率開始一段雨天
            length = int(rng.integers(2, 5))   # 連續下 2～4 天
            rain[day:day + length] = True
            day += length
        else:
            day += 1
    return rain


def simulate_device(name, place_type, times):
    """產生「一台裝置」在指定時間點的溫濕度"""
    cfg = PLACE_TYPES[place_type]
    rng = np.random.default_rng(zlib.crc32(name.encode("utf-8")))  # 每台裝置固定的亂數
    hour = times.hour + times.minute / 60

    # 1. 一天中的變化：清晨濕度高、下午較低
    daily = 4 * np.cos((hour - 5) / 24 * 2 * np.pi)

    # 2. 下雨天濕度上升，而且雨下越久越潮（累積效果）
    day_index = (times.normalize() - times[0].normalize()).days
    rain_days = make_rain_days(day_index.max() + 1)
    streak, streak_by_day = 0, []
    for is_rain in rain_days:
        streak = min(streak + 1, 3) if is_rain else max(streak - 1, 0)
        streak_by_day.append(streak)
    rain_effect = np.array([streak_by_day[d] for d in day_index]) * 5

    # 3. 浴室：每天晚上 21:00～21:30 洗澡，濕度飆高後慢慢下降
    shower = np.zeros(len(times))
    if place_type == "浴室":
        minutes_after = ((hour - 21) % 24) * 60
        shower = np.where(minutes_after < 30, 25, 25 * np.exp(-(minutes_after - 30) / 60))
        shower = np.where(minutes_after < 300, shower, 0)

    # 4. 隨機雜訊（感測器誤差）
    noise = rng.normal(0, 1.5, len(times))

    humidity = np.clip(cfg["base_rh"] + daily + rain_effect + shower + noise, 35, 99)
    temp = cfg["base_temp"] - 2 * np.cos((hour - 4) / 24 * 2 * np.pi) + rng.normal(0, 0.3, len(times))

    return pd.DataFrame({
        "time": times,
        "location": name,
        "temperature": np.round(temp, 1),
        "humidity": np.round(humidity, 1),
    })


def load_devices():
    return pd.read_csv(DEVICES_CSV)


def add_device(name, place_type):
    """新增一台裝置，並幫它產生跟其他裝置同一段時間的模擬資料"""
    devices = load_devices()
    if name in devices["name"].values:
        raise ValueError("已經有同名的裝置了")
    data = pd.read_csv(SENSOR_CSV, parse_dates=["time"])
    times = pd.DatetimeIndex(sorted(data["time"].unique()))

    new_id = f"D{len(devices) + 1:03d}"
    while new_id in devices["device_id"].values:
        new_id = f"D{int(new_id[1:]) + 1:03d}"

    devices.loc[len(devices)] = [new_id, name, place_type, pd.Timestamp.now().strftime("%Y-%m-%d")]
    devices.to_csv(DEVICES_CSV, index=False, encoding="utf-8-sig")

    data = pd.concat([data, simulate_device(name, place_type, times)], ignore_index=True)
    data.to_csv(SENSOR_CSV, index=False, encoding="utf-8-sig")


def delete_device(name):
    """刪除一台裝置和它的所有資料"""
    devices = load_devices()
    devices[devices["name"] != name].to_csv(DEVICES_CSV, index=False, encoding="utf-8-sig")
    data = pd.read_csv(SENSOR_CSV)
    data[data["location"] != name].to_csv(SENSOR_CSV, index=False, encoding="utf-8-sig")


def generate():
    """重新產生預設的 4 台裝置和它們的資料（會覆蓋原本的檔案）"""
    end = pd.Timestamp.now().floor("10min")
    times = pd.date_range(end=end, periods=DAYS * 24 * 6, freq=FREQ)

    DATA_DIR.mkdir(exist_ok=True)
    today = pd.Timestamp.now().strftime("%Y-%m-%d")
    devices = pd.DataFrame(
        [(f"D{i + 1:03d}", name, ptype, today) for i, (name, ptype) in enumerate(DEFAULT_DEVICES)],
        columns=["device_id", "name", "type", "added"],
    )
    devices.to_csv(DEVICES_CSV, index=False, encoding="utf-8-sig")

    df = pd.concat([simulate_device(n, t, times) for n, t in DEFAULT_DEVICES], ignore_index=True)
    df.to_csv(SENSOR_CSV, index=False, encoding="utf-8-sig")
    print(f"已產生 {len(devices)} 台裝置、{len(df)} 筆資料")
    print(df.groupby("location")["humidity"].describe().round(1))


if __name__ == "__main__":
    generate()
