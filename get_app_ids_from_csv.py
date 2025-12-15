#!/usr/bin/env python3
"""
get_app_ids_from_csv.py

Reads a CSV of app names (category, level, app_name, company_name)
and uses Apple's iTunes Search API to find the App Store ID (trackId)
for each app.

One JSON file is written NEXT TO the CSV:
  <csv_stem>_with_ids.json

Example CSV header:

category,level,app_name,company_name
weather2,top,Weather - The Weather Channel,The Weather Channel Interactive
weather2,top,AccuWeather: Weather Forecast,AccuWeather International Inc.
...
"""

import csv
import json
import re
import sys
from pathlib import Path

import requests


# --- Helpers for company-name comparison -------------------------------------

STOP_WORDS = {
    "inc", "inc.", "llc", "l.l.c", "corp", "corporation", "company", "co",
    "co.", "gmbh", "ltd", "ltd.", "limited", "sa", "s.a.", "bv", "b.v.",
    "plc", "srl", "oy", "ab", "ag"
}


def normalize_company_name(name: str) -> str:
    """
    Lowercase, strip punctuation, remove common suffix words like 'Inc.' etc.,
    collapse whitespace. Returns a simple string for fuzzy matching.
    """
    if not name:
        return ""

    # Lowercase
    n = name.lower()

    # Replace & with 'and'
    n = n.replace("&", " and ")

    # Keep only letters, digits, and spaces
    n = re.sub(r"[^a-z0-9\s]", " ", n)

    # Remove stop words
    parts = [p for p in n.split() if p and p not in STOP_WORDS]

    return " ".join(parts)


def seller_matches_company(seller: str, company: str) -> bool:
    """
    Heuristic: normalized company name must be a substring of normalized seller
    or vice versa.
    """
    s = normalize_company_name(seller)
    c = normalize_company_name(company)
    if not s or not c:
        return False
    return s in c or c in s


# --- Apple Search API ---------------------------------------------------------


def search_app_store(term: str, country: str = "us", limit: int = 5):
    """
    Call Apple's iTunes Search API to get up to `limit` matches for a term.
    Returns the full JSON 'results' list.
    """
    url = "https://itunes.apple.com/search"
    params = {
        "term": term,
        "country": country,
        "entity": "software",
        "limit": limit,
    }
    resp = requests.get(url, params=params, timeout=10)
    resp.raise_for_status()
    data = resp.json()
    return data.get("results", [])


def choose_best_match(results, company_name: str):
    """
    Given a list of results from the iTunes search API and the expected
    company_name from the CSV, choose the best result.

    Preference:
      1. first result whose sellerName matches company_name heuristically
      2. otherwise, just return the first result (but mark match_quality='low')
    """
    if not results:
        return None, None  # (best_result, match_quality)

    # First pass: try to find sellerName that matches company_name
    for r in results:
        seller = r.get("sellerName") or ""
        if seller_matches_company(seller, company_name):
            return r, "high"

    # Fallback: take the first result
    return results[0], "low"


# --- Main script --------------------------------------------------------------


def main():
    if len(sys.argv) < 2:
        print("Usage: python get_app_ids_from_csv.py <apps_csv> [country_code]")
        print("Example: python get_app_ids_from_csv.py apps_weather2_top.csv us")
        sys.exit(1)

    csv_path = Path(sys.argv[1]).resolve()
    country = sys.argv[2] if len(sys.argv) > 2 else "us"

    if not csv_path.exists():
        sys.exit(f"CSV file not found: {csv_path}")

    out_path = csv_path.with_name(csv_path.stem + "_with_ids.json")

    results = {}

    with csv_path.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        required_cols = {"category", "level", "app_name", "company_name"}
        if not required_cols.issubset(reader.fieldnames or []):
            sys.exit(
                f"CSV must have columns: {required_cols}, "
                f"found: {reader.fieldnames}"
            )

        for row in reader:
            category = row["category"].strip()
            level = row["level"].strip()
            app_name = row["app_name"].strip()
            company_name = row["company_name"].strip()

            key = f"{category}/{level}/{app_name}"
            print(f"▶ Searching for: {key}  (company={company_name!r})")

            try:
                api_results = search_app_store(app_name, country=country, limit=5)
            except Exception as e:
                print(f"  ✗ Search failed: {e}")
                api_results = []

            best, quality = choose_best_match(api_results, company_name)

            if not best:
                print("  ⚠ No results from iTunes API")
                out_entry = {
                    "category": category,
                    "level": level,
                    "app_name": app_name,
                    "company_name": company_name,
                    "match_quality": "none",
                    "itunes_result": None,
                }
            else:
                track_id = best.get("trackId")
                track_name = best.get("trackName")
                seller = best.get("sellerName")

                print(
                    f"  ✔ Selected trackId={track_id}, trackName={track_name!r}, "
                    f"sellerName={seller!r}, match_quality={quality}"
                )

                out_entry = {
                    "category": category,
                    "level": level,
                    "app_name": app_name,
                    "company_name": company_name,
                    "match_quality": quality,
                    "itunes_result": {
                        "trackId": track_id,
                        "trackName": track_name,
                        "bundleId": best.get("bundleId"),
                        "sellerName": seller,
                        "primaryGenreName": best.get("primaryGenreName"),
                    },
                }

            results[key] = out_entry

    out_path.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"\n Wrote AppID mapping with match quality to {out_path}")


if __name__ == "__main__":
    main()
