"""
產生模擬的室內溫濕度資料（跟著時間往前走）
- 裝置清單存在 data/devices.csv
- 每次呼叫 load_sensor_data()，都會產生「到現在為止的最近 30 天」資料
- 亂數依照「實際日期」固定：同一天的資料不管什麼時候看都一樣，就像真的歷史紀錄
"""
import zlib
from pathlib import Path

import numpy as np
import pandas as pd

DATA_DIR = Path("data")
DEVICES_CSV = DATA_DIR / "devices.csv"

DAYS = 30
FREQ = "10min"
EPOCH = pd.Timestamp("2026-01-01")   # 下雨天的計算從這一天開始往後推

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


def now_taipei():
    """台灣現在的時間（雲端伺服器用的是 UTC，所以要換算）"""
    return pd.Timestamp.now(tz="Asia/Taipei").tz_localize(None)


def rain_streaks(end_date):
    """
    從 EPOCH 一天一天往後推，決定每天有沒有下雨，並算出「連續下雨的累積效果」。
    每一天用自己的日期當亂數種子，所以同一天的結果永遠一樣。
    回傳：{日期: 累積效果(0～3)}
    """
    streaks, streak, rainy = {}, 0, False
    for d in pd.date_range(EPOCH, end_date, freq="D"):
        rng = np.random.default_rng(d.toordinal())
        # 天氣有延續性：昨天下雨，今天比較可能也下雨
        rainy = rng.random() < (0.6 if rainy else 0.15)
        streak = min(streak + 1, 3) if rainy else max(streak - 1, 0)
        streaks[d] = streak
    return streaks


def simulate_device(name, place_type, times, streaks):
    """產生「一台裝置」在指定時間點的溫濕度"""
    cfg = PLACE_TYPES.get(place_type, PLACE_TYPES["其他"])
    hour = times.hour + times.minute / 60
    days = times.normalize()

    # 1. 一天中的變化：清晨濕度高、下午較低
    daily = 4 * np.cos((hour - 5) / 24 * 2 * np.pi)

    # 2. 下雨天濕度上升，而且雨下越久越潮（累積效果）
    rain_effect = np.array([streaks[d] for d in days]) * 5

    # 3. 浴室：每天晚上 21:00～21:30 洗澡，濕度飆高後慢慢下降
    shower = np.zeros(len(times))
    if place_type == "浴室":
        minutes_after = ((hour - 21) % 24) * 60
        shower = np.where(minutes_after < 30, 25, 25 * np.exp(-(minutes_after - 30) / 60))
        shower = np.where(minutes_after < 300, shower, 0)

    # 4. 隨機雜訊（感測器誤差）：每台裝置、每一天用固定的亂數
    device_seed = zlib.crc32(name.encode("utf-8"))
    rh_noise = np.empty(len(times))
    t_noise = np.empty(len(times))
    for d in days.unique():
        idx = np.where(days == d)[0]
        minute_of_day = (times[idx].hour * 60 + times[idx].minute) // 10
        rng = np.random.default_rng([device_seed, d.toordinal()])
        rh_all = rng.normal(0, 1.5, 144)
        t_all = rng.normal(0, 0.3, 144)
        rh_noise[idx] = rh_all[minute_of_day]
        t_noise[idx] = t_all[minute_of_day]

    humidity = np.clip(cfg["base_rh"] + daily + rain_effect + shower + rh_noise, 35, 99)
    temp = cfg["base_temp"] - 2 * np.cos((hour - 4) / 24 * 2 * np.pi) + t_noise

    return pd.DataFrame({
        "time": times,
        "location": name,
        "temperature": np.round(temp, 1),
        "humidity": np.round(humidity, 1),
    })


def load_devices():
    if not DEVICES_CSV.exists():
        reset_devices()
    return pd.read_csv(DEVICES_CSV)


def load_sensor_data(devices=None, end=None):
    """產生所有裝置「到 end 為止最近 30 天」的資料（end 沒給就是現在）"""
    if devices is None:
        devices = load_devices()
    end = (end or now_taipei()).floor("10min")
    times = pd.date_range(end=end, periods=DAYS * 24 * 6, freq=FREQ)
    streaks = rain_streaks(end.normalize())
    frames = [simulate_device(r["name"], r["type"], times, streaks) for _, r in devices.iterrows()]
    return pd.concat(frames, ignore_index=True)


def add_device(name, place_type):
    """新增一台裝置（資料會在讀取時自動產生）"""
    devices = load_devices()
    if name in devices["name"].values:
        raise ValueError("已經有同名的裝置了")
    new_id = f"D{len(devices) + 1:03d}"
    while new_id in devices["device_id"].values:
        new_id = f"D{int(new_id[1:]) + 1:03d}"
    devices.loc[len(devices)] = [new_id, name, place_type, now_taipei().strftime("%Y-%m-%d")]
    devices.to_csv(DEVICES_CSV, index=False, encoding="utf-8-sig")


def delete_device(name):
    """刪除一台裝置"""
    devices = load_devices()
    devices[devices["name"] != name].to_csv(DEVICES_CSV, index=False, encoding="utf-8-sig")


def reset_devices():
    """把裝置清單恢復成預設的 4 台"""
    DATA_DIR.mkdir(exist_ok=True)
    today = now_taipei().strftime("%Y-%m-%d")
    pd.DataFrame(
        [(f"D{i + 1:03d}", name, ptype, today) for i, (name, ptype) in enumerate(DEFAULT_DEVICES)],
        columns=["device_id", "name", "type", "added"],
    ).to_csv(DEVICES_CSV, index=False, encoding="utf-8-sig")


if __name__ == "__main__":
    reset_devices()
    df = load_sensor_data()
    print(f"裝置清單已恢復成預設 4 台；目前資料 {len(df)} 筆，時間 {df['time'].min()} ～ {df['time'].max()}")
    print(df.groupby("location")["humidity"].describe().round(1))
