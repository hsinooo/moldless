"""
天氣預報
- fetch_cwa_city() + parse_cwa() + to_daily()：中央氣象署「鄉鎮天氣預報－未來一週」（真實資料）
- get_forecast()：模擬預報（沒有授權碼或 API 出錯時的備用）
兩個函式回傳的格式一樣：
date, weather（晴／多雲／雨）, rain_prob（降雨機率 %）, outdoor_rh（室外濕度 %）, temp（°C）
"""
import numpy as np
import pandas as pd
import requests

CWA_URL = "https://opendata.cwa.gov.tw/api/v1/rest/datastore/{dataset}"

# 各縣市「鄉鎮天氣預報－未來一週」的資料集代碼
CITY_DATASETS = {
    "臺北市": "F-D0047-063",
    "新北市": "F-D0047-071",
    "基隆市": "F-D0047-051",
    "桃園市": "F-D0047-007",
    "新竹市": "F-D0047-055",
    "新竹縣": "F-D0047-011",
    "苗栗縣": "F-D0047-015",
    "臺中市": "F-D0047-075",
    "彰化縣": "F-D0047-019",
    "南投縣": "F-D0047-023",
    "雲林縣": "F-D0047-027",
    "嘉義市": "F-D0047-059",
    "嘉義縣": "F-D0047-031",
    "臺南市": "F-D0047-079",
    "高雄市": "F-D0047-067",
    "屏東縣": "F-D0047-035",
    "宜蘭縣": "F-D0047-003",
    "花蓮縣": "F-D0047-043",
    "臺東縣": "F-D0047-039",
    "澎湖縣": "F-D0047-047",
    "金門縣": "F-D0047-087",
    "連江縣": "F-D0047-083",
}


def _get(d, *names):
    """從 dict 裡依序找名稱（氣象署 JSON 的欄位大小寫偶爾不同，多試幾種寫法）"""
    for n in names:
        if n in d:
            return d[n]
    return None


def _to_num(x):
    """把 "75"、"-"、" " 之類的字串轉成數字，轉不了就回傳 NaN"""
    try:
        return float(x)
    except (TypeError, ValueError):
        return np.nan


def _simplify_weather(text):
    """把氣象署的天氣描述（例如「多雲短暫陣雨」）簡化成 晴／多雲／陰／雨"""
    text = str(text or "")
    if "雨" in text:
        return "雨"
    if text.startswith("晴"):
        return "晴"
    if text.startswith("陰"):
        return "陰"
    return "多雲"


def list_towns(data):
    """從氣象署 JSON 取出這個縣市所有鄉鎮區的名稱"""
    locations = _get(data["records"], "Locations", "locations")[0]
    return [_get(t, "LocationName", "locationName") for t in _get(locations, "Location", "location")]


def parse_cwa(data, town_name=None):
    """
    把氣象署回傳的 JSON 整理成「每 12 小時一列」的表格。
    結構：records → Locations → Location → WeatherElement → Time → ElementValue
    town_name 沒給的話，就用第一個鄉鎮。
    """
    locations = _get(data["records"], "Locations", "locations")[0]
    towns = _get(locations, "Location", "location")
    town = towns[0]
    for t in towns:
        if _get(t, "LocationName", "locationName") == town_name:
            town = t
    elements = _get(town, "WeatherElement", "weatherElement")

    periods = {}  # 以開始時間為 key，把各種天氣要素合併在一起
    for el in elements:
        for t in _get(el, "Time", "time"):
            start = _get(t, "StartTime", "startTime", "DataTime", "dataTime")
            values = _get(t, "ElementValue", "elementValue") or [{}]
            row = periods.setdefault(start, {"start": start})
            for v in values:
                row.update(v)

    df = pd.DataFrame(periods.values())
    df["start"] = pd.to_datetime(df["start"]).dt.tz_localize(None)
    return df


def to_daily(df12, days=7):
    """把每 12 小時的預報合併成每天一列"""
    df12 = df12.dropna(subset=["start"]).copy()
    df12["date"] = df12["start"].dt.normalize()
    df12["rh"] = df12.get("RelativeHumidity", pd.Series(dtype=str)).map(_to_num)
    df12["pop"] = df12.get("ProbabilityOfPrecipitation", pd.Series(dtype=str)).map(_to_num)
    df12["t"] = df12.get("Temperature", pd.Series(dtype=str)).map(_to_num)

    rows = []
    for date, g in df12.groupby("date"):
        day = g[g["start"].dt.hour == 6]          # 白天那一段的天氣描述
        weather_text = (day if len(day) else g)["Weather"].iloc[0] if "Weather" in g else ""
        rain_prob = g["pop"].max()
        rows.append({
            "date": date,
            "weather": _simplify_weather(weather_text),
            "weather_text": weather_text,
            "rain_prob": int(rain_prob) if pd.notna(rain_prob) else 0,
            "outdoor_rh": int(round(g["rh"].mean())) if g["rh"].notna().any() else 0,
            "temp": int(round(g["t"].mean())) if g["t"].notna().any() else 0,
        })

    today = pd.Timestamp.now().normalize()
    daily = pd.DataFrame(rows)
    daily = daily[daily["date"] > today]          # 只留明天以後
    return daily.head(days).reset_index(drop=True)


def fetch_cwa_city(api_key, city):
    """抓某個縣市「所有鄉鎮區」的一週預報（原始 JSON）"""
    resp = requests.get(
        CWA_URL.format(dataset=CITY_DATASETS[city]),
        params={"Authorization": api_key},
        timeout=20,
    )
    resp.raise_for_status()
    return resp.json()


def get_forecast(start_date, days=7):
    """
    模擬預報（備用）。同一個起始日期，每次產生的預報都一樣。
    """
    seed = int(pd.Timestamp(start_date).strftime("%Y%m%d"))
    rng = np.random.default_rng(seed)

    rows = []
    rainy = rng.random() < 0.4
    for i in range(1, days + 1):
        # 天氣有「延續性」：今天下雨，明天比較可能也下雨
        rainy = rng.random() < (0.65 if rainy else 0.3)
        rain_prob = int(rng.integers(60, 95) if rainy else rng.integers(0, 40))
        weather = "雨" if rain_prob >= 60 else ("多雲" if rain_prob >= 30 else "晴")
        rows.append({
            "date": pd.Timestamp(start_date) + pd.Timedelta(days=i),
            "weather": weather,
            "weather_text": weather,
            "rain_prob": rain_prob,
            "outdoor_rh": int(rng.integers(82, 95) if rainy else rng.integers(60, 78)),
            "temp": int(rng.integers(18, 26)),
        })
    return pd.DataFrame(rows)