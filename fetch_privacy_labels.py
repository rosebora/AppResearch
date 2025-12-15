#!/usr/bin/env python3
"""
fetch_privacy_labels.py
-----------------------

Fetch Apple "nutrition label" privacy details for a list of App Store app IDs.

This reimplementation avoids the old amp-api-only approach.

How it works (small list friendly):
  1) Load the app list from app_weather2_selected_with_ids.json
     (produced by get_app_ids_from_csv.py).
  2) For each app:
       - Primary: iTunes lookup API (public) for appPrivacyDetails /
         privacyDetails.
       - Fallback: scrape the public app page for embedded JSON that contains
         privacyDetails.
  3) Save one JSON file per app under:
         privacy_labels/<category>/<level>/<appid>_<slug>_privacy.json

Usage:
  python fetch_privacy_labels.py --ids-json app_weather2_selected_with_ids.json

Optional flags:
  --out-root    Where to write label files (default: privacy_labels)
  --country     Store country code (default: us)
  --locale      Locale/language (default: en-us)
  --delay       Sleep (seconds) between apps to be polite (default: 0.3)
"""

from __future__ import annotations

import argparse
import json
import re
import time
from html import unescape
from pathlib import Path
from typing import Any, Dict, Iterable, Optional, Tuple

import requests
from bs4 import BeautifulSoup


APP_PAGE_URL = "https://apps.apple.com/{country}/app/id{appid}"
LOOKUP_URL = "https://itunes.apple.com/lookup"

# Default storefront for US iOS; helps avoid geo mismatches.
DEFAULT_STOREFRONT = "143441-1,29"

# Regex to harvest <script type="application/json">...</script> blobs.
SCRIPT_JSON_RE = re.compile(
    r"<script[^>]+type=\"application/json\"[^>]*>(.*?)</script>",
    re.IGNORECASE | re.DOTALL,
)


def slugify(name: str) -> str:
    """Turn an app name into a filesystem-friendly slug."""
    slug = re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")
    return slug or "app"


def json_headers() -> Dict[str, str]:
    """Headers for JSON APIs (lookup)."""
    return {
        "Accept": "application/json",
        "User-Agent": (
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
            "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.3 Safari/605.1.15"
        ),
        "Accept-Language": "en-US,en;q=0.9",
        "X-Apple-Store-Front": DEFAULT_STOREFRONT,
    }


def html_headers() -> Dict[str, str]:
    """Headers for fetching the public HTML page."""
    return {
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "User-Agent": (
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
            "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.3 Safari/605.1.15"
        ),
        "Accept-Language": "en-US,en;q=0.9",
    }


def load_app_list(path: Path) -> Iterable[Dict[str, Any]]:
    """
    Convert app_weather2_selected_with_ids.json into a flat iterable of entries.
    Each yielded dict contains: rel_key, app_name, category, level, appid.
    """
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise SystemExit(f"Expected a mapping in {path}, got {type(data)}")

    entries = []
    for rel_key, entry in sorted(data.items()):
        itunes_info = entry.get("itunes_result") or {}
        appid = entry.get("trackId") or itunes_info.get("trackId")
        if not appid:
            # No appid? Skip but keep info for logging.
            entries.append(
                {
                    "rel_key": rel_key,
                    "app_name": entry.get("app_name") or rel_key,
                    "category": entry.get("category") or "unknown_category",
                    "level": entry.get("level") or "unknown_level",
                    "appid": None,
                }
            )
            continue

        entries.append(
            {
                "rel_key": rel_key,
                "app_name": entry.get("app_name") or rel_key,
                "category": entry.get("category") or "unknown_category",
                "level": entry.get("level") or "unknown_level",
                "appid": int(appid),
            }
        )
    return entries


def find_privacy_in_obj(obj: Any) -> Optional[Any]:
    """
    Depth-first search for privacy info in any JSON structure.
    Accepts:
      - privacyDetails / appPrivacyDetails (lookup API)
      - privacyTypes / privacyHeader (page JSON)
      - contentType == "privacyType" shelves
    """
    if isinstance(obj, dict):
        for key, value in obj.items():
            if key in {"privacyTypes"} and value:
                return value
            if key == "contentType" and value == "privacyType":
                return obj
            nested = find_privacy_in_obj(value)
            if nested is not None:
                return nested
    elif isinstance(obj, list):
        for item in obj:
            nested = find_privacy_in_obj(item)
            if nested is not None:
                return nested
    return None


def parse_privacy_from_rendered_html(soup: BeautifulSoup) -> Optional[Any]:
    """
    Parse privacy details from rendered HTML structure.
    Apple now renders privacy data as semantic HTML instead of embedded JSON.

    Handles two formats:
    1. Simple view: <h2> headings with simple <ul> lists of data types
    2. Detailed view: Articles with <h2>, purpose sections with <h3>, and nested categories
    """
    try:
        cards = []

        # Look for detailed view articles (contain purpose-specific breakdowns)
        detailed_articles = soup.find_all('article')

        for article in detailed_articles:
            h2 = article.find('h2')
            if not h2:
                continue

            h2_text = h2.get_text(strip=True)

            # Check if this is a privacy-related heading
            privacy_keywords = [
                'Data Used to Track You',
                'Data Linked to You',
                'Data Not Linked to You',
                'Data Collected',
            ]

            if not any(keyword.lower() in h2_text.lower() for keyword in privacy_keywords):
                continue

            # Extract the detail paragraph
            detail = None
            detail_elem = h2.find_next_sibling('p')
            if detail_elem:
                detail = detail_elem.get_text(strip=True)

            # Look for purpose sections (detailed view)
            purpose_sections = article.find_all('section', class_=lambda c: c and 'purpose-section' in c)

            if purpose_sections:
                # Detailed view with purposes
                categories = []

                for section in purpose_sections:
                    h3 = section.find('h3')
                    if not h3:
                        continue

                    purpose_name = h3.get_text(strip=True)

                    # Find all purpose-category items in this section
                    purpose_categories = section.find_all('li', class_=lambda c: c and 'purpose-category' in c)

                    for cat_li in purpose_categories:
                        # Extract category title
                        title_span = cat_li.find('span', class_=lambda c: c and 'category-title' in c)
                        if not title_span:
                            continue

                        category_title = title_span.get_text(strip=True)

                        # Extract data types from nested ul
                        data_types = []
                        data_types_ul = cat_li.find('ul', class_=lambda c: c and 'privacy-data-types' in c)
                        if data_types_ul:
                            for data_li in data_types_ul.find_all('li', recursive=False):
                                data_type = data_li.get_text(strip=True)
                                if data_type:
                                    data_types.append(data_type)

                        # Add category with purpose prefix
                        if data_types:
                            categories.append({
                                'title': f"{purpose_name}: {category_title}",
                                'dataTypes': data_types
                            })

                if categories:
                    cards.append({
                        'title': h2_text,
                        'detail': detail,
                        'categories': categories
                    })
            else:
                # Simple view - just extract data types from list
                categories = []
                list_elem = h2.find_next_sibling('ul')
                if list_elem:
                    for li in list_elem.find_all('li', recursive=False):
                        data_type = li.get_text(strip=True)
                        if data_type:
                            categories.append({
                                'title': data_type,
                                'dataTypes': [data_type]
                            })

                if detail or categories:
                    cards.append({
                        'title': h2_text,
                        'detail': detail,
                        'categories': categories
                    })

        if cards:
            # Deduplicate cards by title, keeping the one with most categories
            seen = {}
            for card in cards:
                title = card.get('title', '')
                if title not in seen or len(card.get('categories', [])) > len(seen[title].get('categories', [])):
                    seen[title] = card

            deduplicated_cards = list(seen.values())

            # Return in format expected by summarize_privacy()
            return {
                'privacyTypes': {
                    'contentType': 'privacyType',
                    'items': deduplicated_cards
                }
            }

    except Exception as e:
        # Silent failure, will try other strategies
        pass

    return None


def parse_privacy_from_html(html: str) -> Optional[Any]:
    """
    Parse privacy details from the HTML by checking:
      1) Rendered HTML structure (new approach for current App Store)
      2) storePlatformData JSON blob embedded in the page (legacy)
      3) <script type="application/json"> blobs (legacy)
      4) privacy sections in the rendered HTML (privacyHeader/privacyTypes/...) (legacy)
      5) loose inline privacyDetails objects (legacy)
    """

    # If the whole response is JSON, try to parse directly first.
    try:
        maybe_json = json.loads(html)
        found = find_privacy_in_obj(maybe_json)
        if found is not None:
            return found
    except Exception:
        pass

    # Strategy 1: Parse rendered HTML structure (current App Store format)
    try:
        soup = BeautifulSoup(html, "lxml")
        found = parse_privacy_from_rendered_html(soup)
        if found is not None:
            return found
    except Exception:
        pass

    def balanced_json_with_key(text: str, key: str) -> Optional[Dict[str, Any]]:
        """Return the first JSON object containing the given key using brace balancing."""
        idx = text.find(key)
        if idx == -1:
            return None
        start = text.rfind("{", 0, idx)
        if start == -1:
            start = idx
        depth = 0
        in_str = False
        escape = False
        end = None
        for pos in range(start, len(text)):
            ch = text[pos]
            if in_str:
                if escape:
                    escape = False
                elif ch == "\\":
                    escape = True
                elif ch == '"':
                    in_str = False
            else:
                if ch == '"':
                    in_str = True
                elif ch == "{":
                    depth += 1
                elif ch == "}":
                    depth -= 1
                    if depth == 0:
                        end = pos
                        break
        if end is None:
            return None
        try:
            return json.loads(text[start : end + 1])
        except Exception:
            return None

    def extract_store_platform_data(text: str) -> Optional[Dict[str, Any]]:
        """Extract the storePlatformData JSON object via brace balancing."""
        marker = '"storePlatformData"'
        idx = text.find(marker)
        if idx == -1:
            return None
        start = text.find("{", idx)
        if start == -1:
            return None

        depth = 0
        in_str = False
        escape = False
        end = None
        for pos in range(start, len(text)):
            ch = text[pos]
            if in_str:
                if escape:
                    escape = False
                elif ch == "\\":
                    escape = True
                elif ch == '"':
                    in_str = False
            else:
                if ch == '"':
                    in_str = True
                elif ch == "{":
                    depth += 1
                elif ch == "}":
                    depth -= 1
                    if depth == 0:
                        end = pos
                        break
        if end is None:
            return None
        blob = text[start : end + 1]
        try:
            return json.loads(blob)
        except Exception:
            return None

    # 1) storePlatformData (contains product-dv results with privacy info)
    spd = extract_store_platform_data(html)
    if spd:
        found = find_privacy_in_obj(spd)
        if found is not None:
            return found

    # 2) scan script JSON blobs
    for match in SCRIPT_JSON_RE.finditer(html):
        blob = unescape(match.group(1)).strip()
        if not blob:
            continue
        try:
            data = json.loads(blob)
        except Exception:
            continue
        found = find_privacy_in_obj(data)
        if found is not None:
            return found

    # 3) Attempt to parse rendered privacy sections with known IDs.
    try:
        soup = BeautifulSoup(html, "lxml")
        section_ids = ["privacyTypes", "privacyHeader", "privacyFooter"]
        sections = {}
        for sid in section_ids:
            sec = soup.find(id=sid)
            if sec:
                sections[sid] = {
                    "text": sec.get_text("\n", strip=True),
                    "html": str(sec),
                }
        if sections:
            # If privacyTypes alone is present, return that; otherwise return all found.
            if "privacyTypes" in sections and len(sections) == 1:
                return sections["privacyTypes"]
            return {"privacySections": sections}
    except Exception:
        pass

    # 4) Try brace-balanced JSON that contains "privacyTypes" key.
    bal = balanced_json_with_key(html, '"privacyTypes"')
    if bal:
        found = find_privacy_in_obj(bal)
        if found is not None:
            return found

    # 5) Fallback regex search for an inline privacyDetails object.
    inline_match = re.search(r'"privacyDetails"\s*:\s*({.*?})', html, re.DOTALL)
    if inline_match:
        candidate = inline_match.group(1)
        try:
            return json.loads(candidate)
        except Exception:
            pass
    return None


def summarize_privacy(details: Any) -> Dict[str, Any]:
    """
    Create a trimmed summary:
      - header: optional text from privacyHeader
      - cards: list of {title, detail, categories:[{title, dataTypes}]}
    """

    def extract_header(node: Any) -> Optional[str]:
        if isinstance(node, dict):
            if node.get("contentType") == "privacyHeader":
                items = node.get("items") or []
                for it in items:
                    bt = (
                        it.get("bodyText", {})
                        .get("styledText", {})
                        .get("rawText")
                    )
                    if bt:
                        return bt
            for v in node.values():
                hdr = extract_header(v)
                if hdr:
                    return hdr
        elif isinstance(node, list):
            for v in node:
                hdr = extract_header(v)
                if hdr:
                    return hdr
        return None

    def extract_cards(node: Any) -> list:
        cards = []
        if isinstance(node, dict):
            if node.get("contentType") == "privacyType" and "items" in node:
                for item in node.get("items", []):
                    title = item.get("title")
                    detail = item.get("detail")
                    # Some cards include a bodyText styledText instead of detail.
                    if not detail:
                        detail = (
                            item.get("bodyText", {})
                            .get("styledText", {})
                            .get("rawText")
                        )
                    categories = []

                    # Categories directly on the item.
                    for cat in item.get("categories", []) or []:
                        categories.append(
                            {
                                "title": cat.get("title"),
                                "dataTypes": cat.get("dataTypes") or [],
                            }
                        )

                    # Purposes with nested categories (each category has dataTypes).
                    for purpose in item.get("purposes", []) or []:
                        for cat in purpose.get("categories", []) or []:
                            categories.append(
                                {
                                    "title": f"{purpose.get('title')}: {cat.get('title')}",
                                    "dataTypes": cat.get("dataTypes") or [],
                                }
                            )

                    cards.append(
                        {
                            "title": title,
                            "detail": detail,
                            "categories": categories,
                        }
                    )
            else:
                for v in node.values():
                    cards.extend(extract_cards(v))
        elif isinstance(node, list):
            for v in node:
                cards.extend(extract_cards(v))
        return cards

    header = extract_header(details)
    cards = extract_cards(details)
    return {"header": header, "cards": cards}


class ApplePrivacyClient:
    """Encapsulates the fetching strategies."""

    def __init__(self, country: str, locale: str):
        self.country = country.lower()
        self.locale = locale.lower()
        self.session = requests.Session()

    def fetch_privacy_details(self, appid: int) -> Tuple[Optional[Any], Optional[str]]:
        """
        Try iTunes lookup API -> HTML scrape.
        Returns (privacy_details, html_used_for_scrape)
        """
        html_cache: Optional[str] = None

        # Strategy 1: iTunes lookup API.
        try:
            params = {
                "id": appid,
                "country": self.country,
                "entity": "software",
                "l": self.locale,
            }
            resp = self.session.get(
                LOOKUP_URL, params=params, headers=json_headers(), timeout=15
            )
            resp.raise_for_status()
            payload = resp.json()
            if not payload.get("results"):
                print("  ⚠ iTunes lookup returned no results")
            else:
                print(f"  ℹ iTunes lookup returned {len(payload.get('results', []))} result(s)")
            for result in payload.get("results", []):
                if int(result.get("trackId", 0)) != int(appid):
                    continue
                details = (
                    result.get("appPrivacyDetails")
                    or result.get("privacyDetails")
                    or result.get("privacy")
                )
                if details:
                    return details, None
            print("  ⚠ iTunes lookup returned no privacyDetails")
        except Exception as exc:
            print(f"  ⚠ iTunes lookup fallback failed for {appid}: {exc}")

        # Strategy 2: fetch the public app page and scrape privacy sections / JSON.
        try:
            url = APP_PAGE_URL.format(country=self.country, appid=appid)
            html_cache = html_cache or self.session.get(
                url, headers=html_headers(), timeout=20
            ).text
            details = parse_privacy_from_html(html_cache)
            if details:
                return details, html_cache
        except Exception as exc:
            print(f"  ⚠ HTML scrape failed for {appid}: {exc}")

        return None, html_cache


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Fetch Apple privacy labels (privacyDetails) for apps."
    )
    parser.add_argument(
        "--ids-json",
        required=True,
        help="Path to *_with_ids.json produced by get_app_ids_from_csv.py",
    )
    parser.add_argument(
        "--out-root",
        default="privacy_labels",
        help="Directory to store labels (default: privacy_labels)",
    )
    parser.add_argument("--country", default="us", help="Store country code (default: us)")
    parser.add_argument(
        "--locale", default="en-us", help="Locale/language for labels (default: en-us)"
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=0.3,
        help="Sleep seconds between apps (default: 0.3)",
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Re-fetch even if an output file already exists.",
    )
    args = parser.parse_args()

    ids_path = Path(args.ids_json).expanduser().resolve()
    if not ids_path.exists():
        raise SystemExit(f"✗ ids-json file not found: {ids_path}")

    out_root = Path(args.out_root).expanduser().resolve()
    out_root.mkdir(parents=True, exist_ok=True)

    apps = list(load_app_list(ids_path))
    client = ApplePrivacyClient(country=args.country, locale=args.locale)

    print(f"Loaded {len(apps)} apps from {ids_path}")
    print(f"Saving privacy labels under {out_root}\n")

    for entry in apps:
        rel_key = entry["rel_key"]
        app_name = entry["app_name"]
        category = entry["category"]
        level = entry["level"]
        appid = entry["appid"]

        if not appid:
            print(f"⏭  Skipping {rel_key}: no appid available")
            continue

        slug = slugify(app_name)
        out_dir = out_root / category / level
        out_dir.mkdir(parents=True, exist_ok=True)
        out_path = out_dir / f"{appid}_{slug}_privacy.json"

        if out_path.exists() and not args.overwrite:
            print(f"⏭  Skipping {rel_key} (appid={appid}) – already exists.")
            continue
        elif out_path.exists():
            print(f"↻  Overwriting existing file for {rel_key} (appid={appid})")

        print(f"▶ Fetching privacy label for {rel_key} (appid={appid})")
        details, html_used = client.fetch_privacy_details(appid)

        if details:
            summary = summarize_privacy(details)
            result = {
                "appid": appid,
                "app_name": app_name,
                "category": category,
                "level": level,
                "privacy": summary,
            }
            out_path.write_text(json.dumps(result, indent=2), encoding="utf-8")
            print(f"  ✔ Saved to {out_path}\n")
        else:
            # Save a placeholder so failures are recorded for inspection.
            placeholder = {
                "appid": appid,
                "app_name": app_name,
                "category": category,
                "level": level,
                "privacyDetails": None,
                "note": "No privacy details found via lookup or scrape.",
            }
            if html_used:
                placeholder["sample_html_snippet"] = html_used
            out_path.write_text(json.dumps(placeholder, indent=2), encoding="utf-8")
            print(f"  ⚠ No privacy details found; wrote placeholder to {out_path}\n")

        if args.delay:
            time.sleep(args.delay)

    print("✅ Done.")


if __name__ == "__main__":
    main()
