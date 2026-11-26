import json
import tomllib

import requests

# 從 secrets.toml 讀授權碼
with open(".streamlit/secrets.toml", "rb") as f:
    API_KEY = tomllib.load(f)["CWA_API_KEY"]

DATASET = "F-D0047-071"   # 新北市 鄉鎮天氣預報－未來一週
TOWN = "新莊區"

url = f"https://opendata.cwa.gov.tw/api/v1/rest/datastore/{DATASET}"
resp = requests.get(url, params={"Authorization": API_KEY, "LocationName": TOWN}, timeout=15)
print("狀態碼：", resp.status_code)

data = resp.json()
with open("cwa_sample.json", "w", encoding="utf-8") as f:
    json.dump(data, f, ensure_ascii=False, indent=2)
print("已存成 cwa_sample.json")
print(json.dumps(data, ensure_ascii=False)[:1500])