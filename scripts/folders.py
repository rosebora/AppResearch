#!/usr/bin/env python3
import os

# Base directory where you want to create everything
BASE_DIR = "/Users/gulnurbora/Library/Mobile Documents/com~apple~CloudDocs/App Research/weather2"

# Folder structure (top/middle/bottom with app names)
apps = {
    "top": [
        "Weather - The Weather Channel",
        "AccuWeather: Weather Forecast",
        "WeatherBug: Weather Forecast",
        "Windy.app — Wind, Tides, Radar",
        "Windy.com",
        "CARROT Weather: Alerts & Radar",
        "Element: Weather Radar",
        "DeerCast-Prep. Predict. Pursue",
        "MyRadar Accurate Weather Radar",
        "Weather & Radar - Storm radar"
    ],
    "middle": [
        "FEMA",
        "Tide Alert (NOAA) - Tide Chart",
        "Alpenglow: Sunset Predictions",
        "IQAir AirVisual | Air Quality",
        "SKAI - NOAA Weather Radar",
        "Mississippi LIVE Weather",
        "Weather Watch - Live Forecast",
        "Tide Guide: Charts & Tables",
        "Thermometer++ App",
        "Weather Radar - Local channel"
    ],
    "bottom": [
        "Garmin Pilot",
        "Lunar - Moon Phase & Widget",
        "Deluxe Moon Pro • App & Widget",
        "RainViewer: NOAA Weather Radar",
        "Weather+",
        "La Crosse View",
        "Surf-Forecast.com",
        "Range Vision",
        "Thermometer - Indoor & Outdoor",
        "Marine Weather Forecast Pro"
    ]
}

def normalize_name(name: str) -> str:
    # Take first 2 words, lowercase, replace spaces/punctuation with underscores
    words = name.split()
    short = "_".join(words[:2]) if len(words) > 1 else words[0]
    short = short.lower()
    return "".join(c if c.isalnum() or c == "_" else "" for c in short)

for level, app_list in apps.items():
    level_dir = os.path.join(BASE_DIR, level)
    os.makedirs(level_dir, exist_ok=True)
    for app in app_list:
        app_dir = os.path.join(level_dir, normalize_name(app))
        os.makedirs(app_dir, exist_ok=True)
        print(f"Created: {app_dir}")

print("✅ Folder hierarchy created")
