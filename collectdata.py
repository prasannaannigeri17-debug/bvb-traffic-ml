from datetime import datetime, timedelta, timezone
import os
import pandas as pd
import requests

# Read API keys from GitHub Actions Secrets (or local environment variables)
TOMTOM_KEY = os.environ.get("TOMTOM_KEY")
OWM_KEY = os.environ.get("OWM_KEY")
CSV_FILE = "bvb_traffic_log.csv"

# Force IST (UTC+5:30) so timestamps match Hubballi local time even on GitHub UTC servers
IST = timezone(timedelta(hours=5, minutes=30))

# Key road checkpoints near KLE Tech (BVB), Vidyanagar, Hubballi
SEGMENTS = {
    "unkal_to_bvb": "15.3712,75.1205",
    "bvb_main_gate": "15.3688,75.1235",
    "vidyanagar_circle": "15.3655,75.1268",
}


def fetch_and_log():
  if not TOMTOM_KEY or not OWM_KEY:
    raise ValueError(
        "Missing TOMTOM_KEY or OWM_KEY in environment variables/secrets."
    )

  now = datetime.now(IST)

  # 1. Fetch Hubballi Weather (Vidyanagar coordinates)
  weather_url = (
      "https://api.openweathermap.org/data/2.5/weather"
      f"?lat=15.3688&lon=75.1235&appid={OWM_KEY}&units=metric"
  )
  w_res = requests.get(weather_url, timeout=15).json()

  temp = w_res.get("main", {}).get("temp", None)
  humidity = w_res.get("main", {}).get("humidity", None)
  visibility = w_res.get("visibility", 10000)
  weather_main = w_res.get("weather", [{}])[0].get("main", "Clear")
  rain_1h = w_res.get("rain", {}).get("1h", 0.0)

  rows = []

  # 2. Fetch Live Traffic Speed for each BVB road segment
  for seg_name, coords in SEGMENTS.items():
    traffic_url = (
        "https://api.tomtom.com/traffic/services/4/flowSegmentData/absolute/10/json"
        f"?key={TOMTOM_KEY}&point={coords}&unit=KMPH"
    )
    t_res = requests.get(traffic_url, timeout=15).json()
    flow = t_res.get("flowSegmentData", {})

    curr_speed = flow.get("currentSpeed", None)
    free_speed = flow.get("freeFlowSpeed", None)
    curr_time = flow.get("currentTravelTime", None)
    free_time = flow.get("freeFlowTravelTime", None)
    confidence = flow.get("confidence", None)

    # Calculate Congestion Index (0.0 = free flow, closer to 1.0 = heavy jam)
    if curr_speed is not None and free_speed and free_speed > 0:
      congestion_index = round(max(0.0, 1.0 - (curr_speed / free_speed)), 3)
    else:
      congestion_index = None

    rows.append({
        "timestamp": now.strftime("%Y-%m-%d %H:%M:%S"),
        "segment_id": seg_name,
        "hour": now.hour,
        "minute": now.minute,
        "day_of_week": now.weekday(),  # 0 = Monday, 6 = Sunday
        "is_weekend": 1 if now.weekday() >= 5 else 0,
        "current_speed_kmph": curr_speed,
        "free_flow_speed_kmph": free_speed,
        "current_travel_time_sec": curr_time,
        "free_flow_travel_time_sec": free_time,
        "confidence": confidence,
        "congestion_index": congestion_index,
        "temp_c": temp,
        "humidity": humidity,
        "visibility_m": visibility,
        "weather_condition": weather_main,
        "rain_1h_mm": rain_1h,
    })

  df_new = pd.DataFrame(rows)
  header_needed = not os.path.exists(CSV_FILE)
  df_new.to_csv(CSV_FILE, mode="a", header=header_needed, index=False)
  print(f"[{now.strftime('%Y-%m-%d %H:%M:%S IST')}] Logged {len(rows)} segments.")


if __name__ == "__main__":
  fetch_and_log()
