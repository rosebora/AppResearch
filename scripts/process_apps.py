#!/usr/bin/env python3
# process_apps.py

import os
import sys
import subprocess
import argparse

def main():
    p = argparse.ArgumentParser(
        description="Traverse a category (e.g. travel) and run the 3-step pipeline on every .dump"
    )
    p.add_argument("category",
                   help="Name of the category folder under App Research (e.g. travel, weather)")
    p.add_argument("--levels", nargs="*",
                   default=["bottom", "middle", "top"],
                   help="Subfolders to process (defaults to bottom_10, mid_10, top_10)")
    args = p.parse_args()

    base = os.path.dirname(os.path.abspath(__file__))  # path to App Research directory
    cat_dir = os.path.join(base, args.category)
    if not os.path.isdir(cat_dir):
        sys.exit(f"✗ Category not found: {cat_dir}")

    for level in args.levels:
        lvl_dir = os.path.join(cat_dir, level)
        if not os.path.isdir(lvl_dir):
            print(f"→ skipping missing level: {level}")
            continue

        for app_name in sorted(os.listdir(lvl_dir)):
            app_dir = os.path.join(lvl_dir, app_name)
            if not os.path.isdir(app_dir):
                continue

            for filename in os.listdir(app_dir):
                if not filename.endswith(".dump"):
                    continue

                dump_path = os.path.join(app_dir, filename)
                base_name = os.path.splitext(filename)[0]
                json1 = os.path.join(app_dir, f"{base_name}.json")
                json2 = os.path.join(app_dir, f"f_{base_name}.json")
                xlsx  = os.path.join(app_dir, f"f_{base_name}.xlsx")

                print(f"\n▶ [{app_name}] processing {filename}")

                # 1) dump → readable JSON
                subprocess.run([
                    sys.executable,
                    os.path.join(base, "scripts", "readable_json.py"),
                    dump_path,
                    json1
                ], check=True)

                # 2) JSON → filtered JSON
                subprocess.run([
                    sys.executable,
                    os.path.join(base, "scripts", "json_data_filter.py"),
                    json1,
                    json2
                ], check=True)

                # 3) filtered JSON → Excel
                subprocess.run([
                    sys.executable,
                    os.path.join(base, "scripts", "excel_recording_data.py"),
                    json2,
                    xlsx
                ], check=True)

                print(f"✔ [{app_name}] done")

if __name__ == "__main__":
    main()
