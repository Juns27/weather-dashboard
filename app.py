import streamlit as st
import requests
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from datetime import datetime, timedelta
import time
import urllib3
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# ── 설정 ──────────────────────────────────────────────
st.set_page_config(
    page_title="동아시아 실시간 날씨 대시보드",
    page_icon="🌏",
    layout="wide",
    initial_sidebar_state="expanded",
)

API_KEY = st.secrets.get("OWM_API_KEY", "") if hasattr(st, "secrets") else ""

CITIES = {
    "🇰🇷 한국": [
        {"name": "서울",   "name_en": "Seoul",    "lat": 37.5665, "lon": 126.9780},
        {"name": "부산",   "name_en": "Busan",    "lat": 35.1796, "lon": 129.0756},
        {"name": "제주",   "name_en": "Jeju",     "lat": 33.4996, "lon": 126.5312},
    ],
    "🇯🇵 일본": [
        {"name": "도쿄",   "name_en": "Tokyo",    "lat": 35.6762, "lon": 139.6503},
        {"name": "오사카", "name_en": "Osaka",    "lat": 34.6937, "lon": 135.5023},
        {"name": "삿포로", "name_en": "Sapporo",  "lat": 43.0618, "lon": 141.3545},
    ],
    "🇨🇳 중국": [
        {"name": "베이징", "name_en": "Beijing",  "lat": 39.9042, "lon": 116.4074},
        {"name": "상하이", "name_en": "Shanghai", "lat": 31.2304, "lon": 121.4737},
        {"name": "청두",   "name_en": "Chengdu",  "lat": 30.5728, "lon": 104.0668},
    ],
}

ALL_CITIES = [c for group in CITIES.values() for c in group]

# ── API 함수 ──────────────────────────────────────────
@st.cache_data(ttl=600)
def fetch_current(api_key: str, lat: float, lon: float):
    url = "https://api.openweathermap.org/data/2.5/weather"
    r = requests.get(url, params={"lat": lat, "lon": lon, "appid": api_key, "units": "metric", "lang": "kr"}, timeout=10, verify=False)
    r.raise_for_status()
    return r.json()

@st.cache_data(ttl=1800)
def fetch_forecast(api_key: str, lat: float, lon: float):
    url = "https://api.openweathermap.org/data/2.5/forecast"
    r = requests.get(url, params={"lat": lat, "lon": lon, "appid": api_key, "units": "metric", "lang": "kr"}, timeout=10, verify=False)
    r.raise_for_status()
    return r.json()

def get_wind_direction(deg: float) -> str:
    dirs = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]
    return dirs[round(deg / 45) % 8]

def weather_icon(desc: str) -> str:
    d = desc.lower()
    if any(w in d for w in ["rain", "비", "drizzle", "shower"]): return "🌧️"
    if any(w in d for w in ["snow", "눈", "sleet"]): return "❄️"
    if any(w in d for w in ["storm", "thunder", "뇌우"]): return "⛈️"
    if any(w in d for w in ["cloud", "구름", "흐림", "overcast"]): return "☁️"
    if any(w in d for w in ["mist", "fog", "haze", "연무", "안개"]): return "🌫️"
    return "☀️"

# ── 샘플 데이터 (API 키 없을 때) ──────────────────────
def sample_current(city: dict) -> dict:
    import random, math
    base_temps = {"Seoul": 18, "Busan": 20, "Jeju": 22, "Tokyo": 21, "Osaka": 22,
                  "Sapporo": 12, "Beijing": 25, "Shanghai": 24, "Chengdu": 20}
    t = base_temps.get(city["name_en"], 20) + random.uniform(-3, 3)
    return {
        "name": city["name_en"],
        "main": {"temp": round(t, 1), "feels_like": round(t - 2, 1),
                 "humidity": random.randint(40, 85), "pressure": random.randint(1005, 1020)},
        "wind": {"speed": round(random.uniform(1, 10), 1), "deg": random.randint(0, 359)},
        "weather": [{"description": random.choice(["맑음", "구름 조금", "흐림", "비"])}],
        "visibility": random.randint(5000, 10000),
        "_sample": True,
    }

def sample_forecast(city: dict) -> dict:
    import random
    base_t = {"Seoul": 18, "Busan": 20, "Jeju": 22, "Tokyo": 21, "Osaka": 22,
              "Sapporo": 12, "Beijing": 25, "Shanghai": 24, "Chengdu": 20}.get(city["name_en"], 20)
    now = datetime.utcnow()
    items = []
    for i in range(40):
        dt = now + timedelta(hours=3 * i)
        hour_factor = -3 * abs((dt.hour - 14) / 14)
        items.append({
            "dt_txt": dt.strftime("%Y-%m-%d %H:%M:%S"),
            "main": {
                "temp": round(base_t + hour_factor + random.uniform(-2, 2), 1),
                "humidity": random.randint(40, 85),
                "pressure": random.randint(1005, 1020),
            },
            "wind": {"speed": round(random.uniform(1, 10), 1)},
            "pop": round(random.uniform(0, 0.6), 2),
            "weather": [{"description": random.choice(["맑음", "구름 조금", "흐림", "비"])}],
        })
    return {"list": items, "_sample": True}

# ── UI ────────────────────────────────────────────────
st.title("🌏 동아시아 실시간 날씨 대시보드")
st.caption("한국 · 일본 · 중국 주요 도시 날씨 및 기후 변동 시각화")

# 사이드바
with st.sidebar:
    st.header("⚙️ 설정")
    api_key_input = st.text_input("OpenWeatherMap API 키", value=API_KEY, type="password",
                                  help="https://openweathermap.org/api 에서 무료 발급")
    use_sample = not bool(api_key_input)
    if use_sample:
        st.info("API 키 없음 → 샘플 데이터로 표시 중")
    else:
        st.success("API 키 적용됨")

    st.divider()
    selected_countries = st.multiselect("국가 선택", list(CITIES.keys()), default=list(CITIES.keys()))
    auto_refresh = st.checkbox("10분마다 자동 새로고침", value=False)
    if st.button("🔄 지금 새로고침"):
        st.cache_data.clear()
        st.rerun()

if auto_refresh:
    time.sleep(600)
    st.rerun()

filtered_cities = [c for country in selected_countries for c in CITIES[country]]

if not filtered_cities:
    st.warning("국가를 하나 이상 선택해주세요.")
    st.stop()

# ── 현재 날씨 수집 ────────────────────────────────────
current_data = []
for city in ALL_CITIES:
    if city not in filtered_cities:
        continue
    try:
        if use_sample:
            d = sample_current(city)
            fc = sample_forecast(city)
        else:
            d = fetch_current(api_key_input, city["lat"], city["lon"])
            fc = fetch_forecast(api_key_input, city["lat"], city["lon"])
        pop = round(fc["list"][0].get("pop", 0) * 100)
        current_data.append({
            "도시": city["name"],
            "도시_en": city["name_en"],
            "위도": city["lat"],
            "경도": city["lon"],
            "기온(°C)": d["main"]["temp"],
            "체감온도(°C)": d["main"]["feels_like"],
            "습도(%)": d["main"]["humidity"],
            "기압(hPa)": d["main"]["pressure"],
            "풍속(m/s)": d["wind"]["speed"],
            "풍향": get_wind_direction(d["wind"].get("deg", 0)),
            "날씨": d["weather"][0]["description"],
            "아이콘": weather_icon(d["weather"][0]["description"]),
            "가시거리(m)": d.get("visibility", 10000),
            "강수확률(%)": pop,
            "국가": next(k for k, v in CITIES.items() if city in v),
        })
    except Exception as e:
        st.warning(f"{city['name']} 데이터 오류: {e}")

if not current_data:
    st.error("날씨 데이터를 불러올 수 없습니다.")
    st.stop()

df = pd.DataFrame(current_data)

# ── 현재 날씨 카드 ────────────────────────────────────
st.subheader("🌡️ 현재 날씨")
for country in selected_countries:
    country_cities = [d for d in current_data if d["국가"] == country]
    if not country_cities:
        continue
    st.markdown(f"**{country}**")
    cols = st.columns(len(country_cities))
    for col, city in zip(cols, country_cities):
        with col:
            st.metric(
                label=f"{city['아이콘']} {city['도시']}",
                value=f"{city['기온(°C)']}°C",
                delta=f"체감 {city['체감온도(°C)']}°C",
            )
            st.caption(
                f"💧 습도 {city['습도(%)']}%  \n"
                f"💨 풍속 {city['풍속(m/s)']}m/s {city['풍향']}  \n"
                f"🌧 강수확률 {city['강수확률(%)']}%  \n"
                f"🌤 {city['날씨']}"
            )

st.divider()

# ── 기온 / 습도 비교 차트 ─────────────────────────────
st.subheader("📊 도시별 비교")
tab1, tab2, tab3, tab4 = st.tabs(["강수 확률", "기온 비교", "습도 · 기압", "지도 시각화"])

with tab1:
    fig_pop = px.bar(
        df.sort_values("강수확률(%)", ascending=False),
        x="도시", y="강수확률(%)", color="국가",
        text="강수확률(%)", title="현재 시간대 강수 확률 (%)",
        color_discrete_map={"🇰🇷 한국": "#003087", "🇯🇵 일본": "#BC002D", "🇨🇳 중국": "#DE2910"},
    )
    fig_pop.update_traces(texttemplate="%{text}%", textposition="outside")
    fig_pop.update_layout(height=400, xaxis_title="", yaxis_title="강수 확률 (%)", yaxis_range=[0, 110])
    st.plotly_chart(fig_pop, use_container_width=True)

with tab2:
    fig = px.bar(df.sort_values("기온(°C)", ascending=False),
                 x="도시", y="기온(°C)", color="국가",
                 text="기온(°C)", title="현재 기온 비교 (°C)",
                 color_discrete_map={"🇰🇷 한국": "#003087", "🇯🇵 일본": "#BC002D", "🇨🇳 중국": "#DE2910"})
    fig.update_traces(textposition="outside")
    fig.update_layout(height=400, xaxis_title="", yaxis_title="기온 (°C)")
    st.plotly_chart(fig, use_container_width=True)

with tab3:
    fig2 = make_subplots(specs=[[{"secondary_y": True}]])
    fig2.add_trace(go.Bar(x=df["도시"], y=df["습도(%)"], name="습도(%)", marker_color="steelblue"), secondary_y=False)
    fig2.add_trace(go.Scatter(x=df["도시"], y=df["기압(hPa)"], name="기압(hPa)", mode="lines+markers",
                              marker=dict(size=8), line=dict(color="tomato", width=2)), secondary_y=True)
    fig2.update_layout(title="습도 및 기압", height=400)
    fig2.update_yaxes(title_text="습도 (%)", secondary_y=False)
    fig2.update_yaxes(title_text="기압 (hPa)", secondary_y=True)
    st.plotly_chart(fig2, use_container_width=True)

with tab4:
    fig_map = px.scatter_geo(
        df, lat="위도", lon="경도", color="국가", size="기온(°C)",
        hover_name="도시", text="도시",
        hover_data={"기온(°C)": True, "습도(%)": True, "날씨": True, "위도": False, "경도": False},
        title="동아시아 현재 기온 지도",
        color_discrete_map={"🇰🇷 한국": "#003087", "🇯🇵 일본": "#BC002D", "🇨🇳 중국": "#DE2910"},
        center={"lat": 35, "lon": 125}, scope="asia",
        size_max=40,
    )
    fig_map.update_traces(textposition="top center")
    fig_map.update_layout(height=500)
    st.plotly_chart(fig_map, use_container_width=True)

st.divider()

# ── 5일 예보 시계열 ───────────────────────────────────
st.subheader("📈 5일 기온 예보 추이")

forecast_city_options = [c["name"] for c in filtered_cities]
selected_forecast_cities = st.multiselect(
    "예보를 볼 도시 선택", forecast_city_options,
    default=forecast_city_options[:min(3, len(forecast_city_options))]
)

if selected_forecast_cities:
    fig_fc = go.Figure()
    for city in filtered_cities:
        if city["name"] not in selected_forecast_cities:
            continue
        try:
            if use_sample:
                fc = sample_forecast(city)
            else:
                fc = fetch_forecast(api_key_input, city["lat"], city["lon"])

            times = [item["dt_txt"] for item in fc["list"]]
            temps = [item["main"]["temp"] for item in fc["list"]]
            fig_fc.add_trace(go.Scatter(x=times, y=temps, mode="lines+markers",
                                        name=city["name"], line=dict(width=2)))
        except Exception as e:
            st.warning(f"{city['name']} 예보 오류: {e}")

    fig_fc.update_layout(
        title="5일 기온 예보 (3시간 간격)",
        xaxis_title="날짜/시간",
        yaxis_title="기온 (°C)",
        height=400,
        hovermode="x unified",
    )
    st.plotly_chart(fig_fc, use_container_width=True)

st.divider()

# ── 강수 확률 히트맵 ──────────────────────────────────
st.subheader("🌧️ 강수 확률 히트맵 (향후 5일)")

heat_data = {}
date_labels = set()

for city in filtered_cities:
    try:
        if use_sample:
            fc = sample_forecast(city)
        else:
            fc = fetch_forecast(api_key_input, city["lat"], city["lon"])

        daily = {}
        for item in fc["list"]:
            date = item["dt_txt"][:10]
            pop = item.get("pop", 0) * 100
            daily[date] = max(daily.get(date, 0), pop)
        heat_data[city["name"]] = daily
        date_labels.update(daily.keys())
    except:
        pass

if heat_data:
    dates_sorted = sorted(date_labels)
    heat_df = pd.DataFrame(
        {city: [heat_data[city].get(d, 0) for d in dates_sorted] for city in heat_data},
        index=dates_sorted
    ).T

    fig_heat = px.imshow(
        heat_df, text_auto=".0f", color_continuous_scale="Blues",
        labels={"color": "강수 확률 (%)"},
        title="도시별 일별 최대 강수 확률 (%)",
        aspect="auto",
    )
    fig_heat.update_layout(height=350)
    st.plotly_chart(fig_heat, use_container_width=True)

st.divider()

# ── 기후 이상 알림 ─────────────────────────────────────
st.subheader("⚠️ 기후 이상 알림")

alerts = []
for city in current_data:
    if city["기온(°C)"] >= 35:
        alerts.append(f"🔴 **{city['도시']}** — 폭염 경보 (기온 {city['기온(°C)']}°C)")
    elif city["기온(°C)"] <= -10:
        alerts.append(f"🔵 **{city['도시']}** — 한파 경보 (기온 {city['기온(°C)']}°C)")
    if city["풍속(m/s)"] >= 14:
        alerts.append(f"🟡 **{city['도시']}** — 강풍 경보 (풍속 {city['풍속(m/s)']}m/s)")
    if city["습도(%)"] >= 90:
        alerts.append(f"🟠 **{city['도시']}** — 고습도 주의 (습도 {city['습도(%)']}%)")

if alerts:
    for a in alerts:
        st.warning(a)
else:
    st.success("현재 기후 이상 없음 — 모든 도시 정상 범위")

# ── 푸터 ──────────────────────────────────────────────
st.divider()
st.caption(f"마지막 업데이트: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}  |  데이터 출처: OpenWeatherMap API")
if use_sample:
    st.caption("⚠️ 현재 샘플 데이터 표시 중 — 실제 날씨 데이터를 보려면 OpenWeatherMap API 키를 입력하세요.")
