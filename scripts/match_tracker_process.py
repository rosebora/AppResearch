#!/usr/bin/env python3
# run_tracker_for_data_collection.py

from pathlib import Path
import subprocess
import sys

def main():
    base = Path(__file__).resolve().parent  # App Research directory
    data_root = base / "data_collection"
    radar_dir = base / "tracker-radar"     # folder with tracker JSONs
    match_script = base / "match_tracker_radar.py"

    if not data_root.is_dir():
        sys.exit(f"✗ data_collection folder not found at: {data_root}")

    if not radar_dir.exists():
        sys.exit(f"✗ tracker-radar folder not found at: {radar_dir}")

    # Find all filtered JSON files under data_collection
    f_jsons = sorted(data_root.rglob("f_*.json"))

    if not f_jsons:
        sys.exit("✗ No f_*.json files found under data_collection")

    print(f"Found {len(f_jsons)} filtered JSON files under data_collection\n")

    for app_json in f_jsons:
        # e.g. f_weatherchannel.json -> tracker_match_weatherchannel.json
        out_path = app_json.with_name(
            app_json.stem.replace("f_", "") + "_tracker_match.json"
        )

        rel = app_json.relative_to(base)

        # Skip if we already processed this app
        if out_path.exists():
            print(f"⏭  Skipping {rel} (output already exists)")
            continue

        print(f"▶ Running Tracker Radar match for: {rel}")

        # Call your existing script as a subprocess
        subprocess.run(
            [
                sys.executable,
                str(match_script),
                "--app-json", str(app_json),
                "--radar-dir", str(radar_dir),
                "--out", str(out_path),
            ],
            check=True,
        )

        print(f"✔ Wrote {out_path.relative_to(base)}\n")

    print("✅ All done.")

if __name__ == "__main__":
    main()
