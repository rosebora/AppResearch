#!/usr/bin/env python3
import argparse, json, re
from collections import Counter
from pathlib import Path
from urllib.parse import urlparse
from tqdm import tqdm

# Optional: better base-domain parsing
try:
    import tldextract
    HAVE_TLDEXTRACT = True
except Exception:
    HAVE_TLDEXTRACT = False

COMMON_MULTI_TLDS = {
    "co.uk","com.au","com.br","com.mx","co.jp","co.in","co.kr","com.tr","com.ar","com.co","co.id"
}

def base_domain_from_host(host: str) -> str:
    if not host: return ""
    host = host.strip().lower()
    if re.match(r"^\d{1,3}(\.\d{1,3}){3}$", host):  # IP
        return host
    if HAVE_TLDEXTRACT:
        ext = tldextract.extract(host)
        return f"{ext.domain}.{ext.suffix}" if ext.suffix else host
    parts = host.split(".")
    if len(parts) <= 2: return host
    last_two = ".".join(parts[-2:]); last_three = ".".join(parts[-3:])
    if last_two in COMMON_MULTI_TLDS and len(parts) >= 3: return ".".join(parts[-3:])
    if last_three in COMMON_MULTI_TLDS and len(parts) >= 4: return ".".join(parts[-4:])
    return ".".join(parts[-2:])

def load_tracker_radar_index(radar_dir: Path) -> dict:
    # Locate data directory
    data_dir = radar_dir / "data" / "tracker_radar"
    if not data_dir.exists():
        data_dir = radar_dir

    index = {}

    # Collect all JSON files
    files = list(data_dir.rglob("*.json"))

    for p in tqdm(files, desc="Indexing Tracker Radar files", unit="file"):
        if p.name in {"entities.json", "categories.json"}:
            continue
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue

        # Skip if JSON root is a list or invalid structure
        if isinstance(data, list):
            continue

        # Only include valid per-domain JSON files
        domain = (data.get("domain") or "").strip().lower()
        if not domain:
            continue

        owner_obj = data.get("owner") or {}
        index[domain] = {
            "domain": domain,
            "owner": owner_obj.get("displayName") or owner_obj.get("name"),
            "categories": data.get("categories") or [],
            "prevalence": data.get("prevalence"),
            "fingerprinting": data.get("fingerprinting"),
            "cookies": data.get("cookies"),
        }

    if not index:
        raise RuntimeError(f"No per-domain JSONs found under: {data_dir}")

    return index

def extract_domains_from_filtered_json(app_json_path: Path) -> dict:
    records = json.loads(app_json_path.read_text(encoding="utf-8"))
    domain_stats = {}
    for rec in records:
        item = rec.get("item") or {}
        req = item.get("request") or {}
        url = req.get("url") or ""
        method = (req.get("method") or "").upper()
        host = urlparse(url).hostname or ""
        base = base_domain_from_host(host)
        if not base: continue
        if base not in domain_stats:
            domain_stats[base] = {"base_domain": base, "hosts_seen": set(), "request_count": 0, "methods": Counter()}
        domain_stats[base]["hosts_seen"].add(host)
        domain_stats[base]["request_count"] += 1
        if method: domain_stats[base]["methods"][method] += 1
    for base, info in domain_stats.items():
        info["hosts_seen"] = sorted(info["hosts_seen"])
        info["methods"] = dict(info["methods"])
    return domain_stats

def enrich_with_tracker_radar(domain_stats: dict, radar_index: dict) -> dict:
    enriched, unknown = [], []
    for base, info in sorted(domain_stats.items()):
        radar = radar_index.get(base)
        entry = {
            "base_domain": base,
            "hosts_seen": info["hosts_seen"],
            "request_count": info["request_count"],
            "methods": info["methods"],
            "tracker_info": None
        }
        if radar:
            entry["tracker_info"] = {
                "owner": radar.get("owner"),
                "categories": radar.get("categories"),
                "prevalence": radar.get("prevalence"),
                "fingerprinting": radar.get("fingerprinting"),
                "cookies": radar.get("cookies"),
            }
            enriched.append(entry)
        else:
            unknown.append(entry)
    summary = {
        "total_unique_base_domains": len(domain_stats),
        "matched_in_tracker_radar": len(enriched),
        "unknown_domains": len(unknown),
        "avg_fingerprinting_score": _safe_avg(
            [e["tracker_info"]["fingerprinting"] for e in enriched if e["tracker_info"] and isinstance(e["tracker_info"].get("fingerprinting"), (int,float))]
        ),
        "avg_cookie_score": _safe_avg(
            [e["tracker_info"]["cookies"] for e in enriched if e["tracker_info"] and isinstance(e["tracker_info"].get("cookies"), (int,float))]
        ),
        "top_owners_by_domains": _top_owners(enriched, topk=5),
    }
    return {"summary": summary, "matched": enriched, "unknown": unknown}

def _safe_avg(vals):
    vals = [v for v in vals if v is not None]
    return round(sum(vals)/len(vals), 4) if vals else None

def _top_owners(enriched, topk=5):
    c = Counter()
    for e in enriched:
        owner = (e.get("tracker_info") or {}).get("owner")
        if owner: c[owner] += 1
    return c.most_common(topk)

def main():
    ap = argparse.ArgumentParser(description="Match one filtered app JSON against DuckDuckGo Tracker Radar.")
    ap.add_argument("--app-json", required=True, help="Path to filtered app JSON (e.g., f_brilliantbible.json)")
    ap.add_argument("--radar-dir", required=True, help="Path to repo root OR data/tracker_radar")
    ap.add_argument("--out", default=None, help="Output JSON path")
    args = ap.parse_args()

    app_json_path = Path(args.app_json).expanduser().resolve()
    radar_dir = Path(args.radar_dir).expanduser().resolve()
    out_path = Path(args.out).expanduser().resolve() if args.out else app_json_path.with_name(app_json_path.stem.replace("f_","") + "_tracker_match.json")

    print(f"[1/3] Indexing Tracker Radar from: {radar_dir}")
    radar_index = load_tracker_radar_index(radar_dir)
    print(f"      Indexed {len(radar_index):,} domains")

    print(f"[2/3] Extracting unique base domains from: {app_json_path.name}")
    domain_stats = extract_domains_from_filtered_json(app_json_path)
    print(f"      Found {len(domain_stats):,} unique base domains")

    print(f"[3/3] Matching + writing → {out_path}")
    enriched = enrich_with_tracker_radar(domain_stats, radar_index)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(enriched, indent=2, ensure_ascii=False), encoding="utf-8")

    print("Done.\nSummary:")
    print(json.dumps(enriched["summary"], indent=2))

if __name__ == "__main__":
    main()
