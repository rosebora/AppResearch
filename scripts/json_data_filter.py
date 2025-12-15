import json
import re
import requests
import argparse


def detect_private_data(data: list):
    output = []

    patterns = {
        # --- GENERAL ---
        "phone_number": re.compile(r"3124012031"),
        "contact_name": re.compile(r"John Doe"),
        "name": re.compile(r"Rose Bora|Jane Smith|Jane|Smith|Rose|Bora"),
        "language_selected": re.compile(r"English"),
        "gender": re.compile(r"Female"),
        "birthday": re.compile(r"12/22/2000|December 22 2000|December 22, 2000"),
        "location": re.compile(r"[+-]?41\.\d{1,},\s*[+-]?-81\.\d{1,}|44013"),
        "common_urls": re.compile(r"https?:\/\/[^\/]*tic[^\/]*|https?://[^\s]*data[^\s]*"),
        "password": re.compile(r"Rorob2003!|Gulnur2003!"),
        "device_info": re.compile(r"Iphone SE|17\.5\.1|MMX53LL/A|CQV7M09JTP|A2595|SE"),
        "device_branding": re.compile(r"Icloud|iOS|charger"),
        "major_brands": re.compile(r"google|facebook|amazon|goog|ggpht|stats|fls|oracle|adobe|Apple"),
        "UUID": re.compile(r"[0-9A-Fa-f]{8}(?:-[0-9A-Fa-f]{4}){3}-[0-9A-Fa-f]{12}|097F913A-E0C0-4B9E-95B2-6DCCA554CC83"),
        "note_app": re.compile(r"My Password is 12345"),
        "email": re.compile(r"cwrutesting123@gmail.com"),
        "image_info": re.compile(r"IMG_0[0|1|2]|1400 x 600|507 KB|365 KB|10 Jan 2025|Friday 10 Jan 2025"),

        # --- COMMON WEATHER INPUTS ---
        "city_entered": re.compile(r"(?i)chicago|albany|washington|cleveland|port chicago|suisun bay"),
        "zipcode_entered": re.compile(r"44103"),
        # "airport_codes": re.compile(r"(?i)\b(CLE|ORD|MDW|JFK|LGA|DFW|ATL|LAX)\b"),
        "temperature_units": re.compile(r"(?i)\b(C|F|Celsius|Fahrenheit)\b"),
        "wind_units": re.compile(r"(?i)\b(mph|kph|knots)\b"),
        "username": re.compile(r"(?i)rosebora"),
        "pilot_info": re.compile(r"(?i)pilot|flight|aviation|aircraft"),

    }



    def recursive_search(obj, path, patterns: re.Pattern, metadata_matches):
        if isinstance(obj, dict):
            for k, v in obj.items():
                new_path = f"{path}.{k}" if path else k
                recursive_search(v, new_path, patterns, metadata_matches)
        elif isinstance(obj, list):
            for index, item in enumerate(obj):
                new_path = f"{path}[{index}]"
                recursive_search(item, new_path, patterns, metadata_matches)
        else:
            for label, pattern in patterns.items():
                match_obj = pattern.search(str(obj))
                if match_obj:
                    metadata_matches.append(
                        {"label": label, "path": path, "match": match_obj.group(0)}
                    )

    for item in data:
        metadata_matches = []
        recursive_search(item, "", patterns, metadata_matches)
        if metadata_matches:
            output.append({"metadata": metadata_matches, "item": item})

    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Filter private/PII out of your readable JSON"
    )
    parser.add_argument("input_json",
                        help="Path to the JSON file to filter (e.g. safety.json)")
    parser.add_argument("output_json",
                        help="Where to write the filtered output (e.g. f_safety.json)")
    args = parser.parse_args()

    input_file  = args.input_json
    output_file = args.output_json

    with open(input_file, "r") as f:
        data = json.load(f)

    filtered_data = detect_private_data(data)
    data_sorted = sorted(filtered_data, key=lambda x: len(x["metadata"]), reverse=True)

    with open(output_file, "w") as f:
        json.dump(data_sorted, f, indent=4)

    print(f"saved to {output_file}")

