#!/usr/bin/env python3
"""
Privacy Label Comparison Script

Compares observed app behavior (from filtered network traffic) vs claimed behavior
(from Apple privacy labels) to detect discrepancies, with focus on under-reporting.
"""

import argparse
import json
import re
from pathlib import Path
from collections import Counter
from typing import Dict, List, Tuple, Optional


# ============================================================================
# CONSTANTS
# ============================================================================

LABEL_TO_PRIVACY_MAPPING = {
    # Location
    "location": {
        "categories": ["location"],
        "apple_types": ["Precise Location", "Coarse Location"],
        "precision_check": True
    },
    "city_entered": {
        "categories": ["location"],
        "apple_types": ["Coarse Location"],
        "precision_check": False
    },
    "zipcode_entered": {
        "categories": ["location"],
        "apple_types": ["Coarse Location"],
        "precision_check": False
    },

    # Identifiers
    "UUID": {
        "categories": ["identifiers"],
        "apple_types": ["User ID", "Device ID"],
        "context_dependent": True
    },
    "device_info": {
        "categories": ["identifiers"],
        "apple_types": ["Device ID"],
        "context_dependent": False
    },
    "device_branding": {
        "categories": ["identifiers"],
        "apple_types": ["Device ID"],
        "context_dependent": False
    },

    # Contact Info
    "name": {
        "categories": ["contact_info"],
        "apple_types": ["Name"],
        "context_dependent": False
    },
    "contact_name": {
        "categories": ["contact_info"],
        "apple_types": ["Name"],
        "context_dependent": False
    },
    "email": {
        "categories": ["contact_info"],
        "apple_types": ["Email Address"],
        "context_dependent": False
    },
    "phone_number": {
        "categories": ["contact_info"],
        "apple_types": ["Phone Number"],
        "context_dependent": False
    },
    "username": {
        "categories": ["contact_info"],
        "apple_types": ["Name", "Other User Contact Info"],
        "context_dependent": False
    },

    # Usage Data
    "major_brands": {
        "categories": ["usage_data"],
        "apple_types": ["Advertising Data", "Product Interaction", "Other Usage Data"],
        "context_dependent": False
    },
    "temperature_units": {
        "categories": ["usage_data"],
        "apple_types": ["Product Interaction"],
        "context_dependent": False
    },
    "wind_units": {
        "categories": ["usage_data"],
        "apple_types": ["Product Interaction"],
        "context_dependent": False
    },

    # Special cases
    "password": {
        "categories": ["sensitive_info"],
        "apple_types": [],
        "context_dependent": False,
        "critical": True
    }
}


# ============================================================================
# HELPER FUNCTIONS
# ============================================================================

def infer_location_precision(match_value: str) -> str:
    """
    Returns 'precise', 'coarse', or 'unknown'

    Precise: Coordinates with 5+ decimal places (accurate to ~1 meter)
    Coarse: ZIP codes, city names, or low-precision coords (1-4 decimals)
    """
    # Check for coordinate pattern: lat,lon with decimals
    coord_pattern = r'[+-]?\d+\.\d+,\s*[+-]?\d+\.\d+'
    coord_match = re.search(coord_pattern, str(match_value))

    if coord_match:
        # Count decimal places in latitude
        lat_part = coord_match.group(0).split(',')[0]
        if '.' in lat_part:
            decimal_places = len(lat_part.split('.')[1])
            return 'precise' if decimal_places >= 5 else 'coarse'

    # Check for ZIP code (5 digits)
    if re.match(r'^\d{5}$', str(match_value).strip()):
        return 'coarse'

    # Check for city names (from json_data_filter.py patterns)
    if re.search(r'(?i)chicago|albany|washington|cleveland|port chicago|suisun bay', str(match_value)):
        return 'coarse'

    return 'unknown'


def normalize_datatype(datatype: str) -> str:
    """Normalize Apple privacy dataType string for matching"""
    return datatype.lower().strip()


# ============================================================================
# CORE PARSING FUNCTIONS
# ============================================================================

def parse_filtered_network_json(json_path: Path) -> Dict:
    """
    Parse filtered network JSON and extract observed boolean flags

    Returns dict with:
        - observed flags (booleans)
        - detection details (evidence counts)
    """
    print(f"  [1/2] Parsing filtered network JSON: {json_path.name}")

    with open(json_path, 'r', encoding='utf-8') as f:
        records = json.load(f)

    # Initialize observed flags
    observed = {
        "location_precise": False,
        "location_coarse": False,
        "identifiers": False,
        "device_id": False,
        "user_id": False,
        "contact_info": False,
        "usage_data": False,
        "diagnostics": False,
        "sensitive_info": False  # passwords
    }

    # Track detection evidence
    evidence = {
        "location": [],
        "identifiers": [],
        "contact_info": [],
        "usage_data": [],
        "sensitive_info": []
    }

    # Count label occurrences
    label_counts = Counter()

    for record in records:
        metadata = record.get('metadata', [])

        for item in metadata:
            label = item.get('label')
            match = item.get('match')
            path = item.get('path', '')

            if not label:
                continue

            label_counts[label] += 1

            # Get mapping info
            mapping = LABEL_TO_PRIVACY_MAPPING.get(label)
            if not mapping:
                continue

            categories = mapping.get('categories', [])

            # Handle location with precision inference
            if label == 'location':
                precision = infer_location_precision(match)
                if precision == 'precise':
                    observed['location_precise'] = True
                    evidence['location'].append({
                        "label": label,
                        "precision": "precise",
                        "match": str(match)[:50],  # Truncate for readability
                        "path": path
                    })
                elif precision == 'coarse':
                    observed['location_coarse'] = True
                    evidence['location'].append({
                        "label": label,
                        "precision": "coarse",
                        "match": str(match)[:50],
                        "path": path
                    })

            # Handle identifiers
            if 'identifiers' in categories:
                observed['identifiers'] = True
                if label in ['device_info', 'device_branding']:
                    observed['device_id'] = True
                elif label == 'UUID':
                    # Simple heuristic: mark both as possible
                    observed['device_id'] = True
                    observed['user_id'] = True

                evidence['identifiers'].append({
                    "label": label,
                    "match": str(match)[:50],
                    "path": path
                })

            # Handle contact info
            if 'contact_info' in categories:
                observed['contact_info'] = True
                evidence['contact_info'].append({
                    "label": label,
                    "match": str(match)[:50],
                    "path": path
                })

            # Handle usage data
            if 'usage_data' in categories:
                observed['usage_data'] = True
                evidence['usage_data'].append({
                    "label": label,
                    "match": str(match)[:50],
                    "path": path
                })

            # Handle sensitive info (passwords - critical)
            if mapping.get('critical'):
                observed['sensitive_info'] = True
                evidence['sensitive_info'].append({
                    "label": label,
                    "match": "***REDACTED***",  # Never log passwords
                    "path": path,
                    "severity": "CRITICAL"
                })

    # Aggregate evidence by label with counts
    detection_details = {}
    for cat, items in evidence.items():
        if items:
            # Group by label and count
            label_groups = {}
            for item in items:
                lbl = item['label']
                if lbl not in label_groups:
                    label_groups[lbl] = {
                        "label": lbl,
                        "count": 0,
                        "examples": []
                    }
                label_groups[lbl]["count"] += 1
                if len(label_groups[lbl]["examples"]) < 3:
                    label_groups[lbl]["examples"].append(item)

            detection_details[cat] = list(label_groups.values())

    print(f"      Detected: {sum(1 for v in observed.values() if v)} categories")
    print(f"      Total labels found: {sum(label_counts.values())} across {len(label_counts)} types")

    return {
        "observed": observed,
        "detection_details": detection_details,
        "label_counts": dict(label_counts)
    }


def parse_privacy_label_json(json_path: Path) -> Dict:
    """
    Parse Apple privacy label JSON and extract claimed boolean flags

    Returns dict with:
        - claimed flags (booleans)
        - app metadata
    """
    print(f"  [2/2] Parsing privacy label JSON: {json_path.name}")

    with open(json_path, 'r', encoding='utf-8') as f:
        data = json.load(f)

    # Initialize claimed flags
    claimed = {
        "location_precise": False,
        "location_coarse": False,
        "identifiers": False,
        "device_id": False,
        "user_id": False,
        "contact_info": False,
        "usage_data": False,
        "diagnostics": False
    }

    # Extract app metadata
    app_info = {
        "app_id": data.get('appid'),
        "app_name": data.get('app_name'),
        "category": data.get('category'),
        "level": data.get('level')
    }

    # Parse privacy cards
    privacy = data.get('privacy', {})
    cards = privacy.get('cards', [])

    # Collect all dataTypes across all cards and categories
    all_datatypes = []

    for card in cards:
        categories = card.get('categories', [])
        for cat in categories:
            datatypes = cat.get('dataTypes', [])
            all_datatypes.extend(datatypes)

    # Normalize and check for each category
    datatypes_normalized = [normalize_datatype(dt) for dt in all_datatypes]

    # Location
    if any('precise location' in dt for dt in datatypes_normalized):
        claimed['location_precise'] = True
    if any('coarse location' in dt for dt in datatypes_normalized):
        claimed['location_coarse'] = True

    # Identifiers
    if any(kw in dt for dt in datatypes_normalized for kw in ['device id', 'user id', 'identifier']):
        claimed['identifiers'] = True
    if any('device id' in dt for dt in datatypes_normalized):
        claimed['device_id'] = True
    if any('user id' in dt for dt in datatypes_normalized):
        claimed['user_id'] = True

    # Contact Info
    if any(kw in dt for dt in datatypes_normalized for kw in ['name', 'email', 'phone', 'contact']):
        claimed['contact_info'] = True

    # Usage Data
    if any(kw in dt for dt in datatypes_normalized for kw in ['usage', 'advertising', 'product interaction']):
        claimed['usage_data'] = True

    # Diagnostics
    if any(kw in dt for dt in datatypes_normalized for kw in ['crash', 'diagnostic', 'performance']):
        claimed['diagnostics'] = True

    print(f"      Claimed: {sum(1 for v in claimed.values() if v)} categories")
    print(f"      Total dataTypes: {len(all_datatypes)}")

    return {
        "claimed": claimed,
        "app_info": app_info,
        "all_datatypes": all_datatypes
    }


# ============================================================================
# COMPARISON LOGIC
# ============================================================================

def compare_flags(observed: Dict, claimed: Dict, app_info: Dict,
                  detection_details: Dict) -> Dict:
    """
    Compare observed vs claimed flags and generate discrepancy report

    Prioritizes under-reporting (observed but not claimed)
    """
    print(f"  [3/3] Comparing observed vs claimed for {app_info['app_name']}")

    discrepancies = []
    under_reporting = []
    over_claiming = []

    # Compare each flag
    for flag in observed.keys():
        obs = observed[flag]
        clm = claimed.get(flag, False)

        if obs and not clm:
            # CRITICAL: App collects but doesn't claim
            discrepancy = {
                "category": flag,
                "observed": obs,
                "claimed": clm,
                "severity": "under_reporting",
                "description": f"App collects {flag.replace('_', ' ')} but doesn't disclose in privacy label"
            }
            discrepancies.append(discrepancy)
            under_reporting.append(discrepancy)

        elif clm and not obs:
            # App claims but we didn't observe
            discrepancy = {
                "category": flag,
                "observed": obs,
                "claimed": clm,
                "severity": "over_claiming",
                "description": f"App claims {flag.replace('_', ' ')} but not detected in network traffic"
            }
            discrepancies.append(discrepancy)
            over_claiming.append(discrepancy)

    # Check for critical password detection
    if observed.get('sensitive_info'):
        under_reporting.append({
            "category": "sensitive_info",
            "observed": True,
            "claimed": False,
            "severity": "CRITICAL",
            "description": "Password transmitted in network traffic - security risk!"
        })

    print(f"      Discrepancies: {len(discrepancies)} total")
    print(f"      Under-reporting: {len(under_reporting)} (CRITICAL)")
    print(f"      Over-claiming: {len(over_claiming)}")

    return {
        "app_info": app_info,
        "observed": observed,
        "claimed": claimed,
        "discrepancies": discrepancies,
        "under_reporting": under_reporting,
        "over_claiming": over_claiming,
        "detection_details": detection_details
    }


# ============================================================================
# FILE PAIRING FUNCTIONS (BATCH MODE)
# ============================================================================

def normalize_slug(s: str) -> str:
    """Normalize slug for fuzzy matching"""
    return s.lower().replace('_', '').replace('-', '').replace(' ', '')


def find_app_pairs(data_root: Path, privacy_root: Path,
                   category: str = None, level: str = None) -> List[Tuple[Path, Path, str]]:
    """
    Find matching pairs of filtered JSONs and privacy JSONs

    Returns list of (filtered_path, privacy_path, app_name) tuples
    """
    print(f"\n{'='*60}")
    print(f"Finding app pairs...")
    print(f"{'='*60}")
    print(f"  Data root: {data_root}")
    print(f"  Privacy root: {privacy_root}")

    if category and level:
        print(f"  Category: {category}, Level: {level}")
        filtered_pattern = data_root / category / level / "*" / "f_*.json"
        privacy_pattern = privacy_root / category / level / "*_privacy.json"
    else:
        print(f"  Searching ALL categories/levels")
        filtered_pattern = data_root / "*" / "*" / "*" / "f_*.json"
        privacy_pattern = privacy_root / "*" / "*" / "*_privacy.json"

    # Find all filtered JSONs
    filtered_files = sorted(data_root.glob(str(filtered_pattern).replace(str(data_root) + '/', '')))

    # Find all privacy JSONs
    privacy_files = sorted(privacy_root.glob(str(privacy_pattern).replace(str(privacy_root) + '/', '')))

    print(f"\n  Found {len(filtered_files)} filtered JSONs")
    print(f"  Found {len(privacy_files)} privacy JSONs")

    # Build privacy index by normalized slug
    privacy_index = {}
    for p_file in privacy_files:
        # Extract slug from filename: {appid}_{slug}_privacy.json
        stem = p_file.stem  # Remove .json
        parts = stem.split('_')

        # Skip first part (appid) and last part ('privacy')
        if len(parts) >= 3:
            slug = '_'.join(parts[1:-1])
            slug_norm = normalize_slug(slug)

            # Also try reading app_name from JSON
            try:
                with open(p_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    app_name = data.get('app_name', '')
                    app_name_norm = normalize_slug(app_name)

                    privacy_index[slug_norm] = (p_file, app_name)
                    if app_name_norm != slug_norm:
                        privacy_index[app_name_norm] = (p_file, app_name)
            except:
                privacy_index[slug_norm] = (p_file, slug)

    # Match filtered files to privacy files
    pairs = []
    unmatched = []

    for f_file in filtered_files:
        # Extract folder name from path: .../category/level/appfolder/f_*.json
        folder_name = f_file.parent.name
        folder_norm = normalize_slug(folder_name)

        # Try to find matching privacy file
        matched = False
        for slug_norm, (p_file, app_name) in privacy_index.items():
            # Match if folder name is substring of slug or vice versa
            if folder_norm in slug_norm or slug_norm in folder_norm:
                pairs.append((f_file, p_file, app_name))
                matched = True
                break

        if not matched:
            unmatched.append(f_file)

    print(f"\n  Matched pairs: {len(pairs)}")
    if unmatched:
        print(f"  ⚠️  Unmatched filtered JSONs: {len(unmatched)}")
        for u in unmatched[:5]:  # Show first 5
            print(f"     - {u.parent.name}")
        if len(unmatched) > 5:
            print(f"     ... and {len(unmatched) - 5} more")

    return pairs


# ============================================================================
# OUTPUT FUNCTIONS
# ============================================================================

def write_json_output(result: Dict, output_path: Path):
    """Write comparison result to JSON file"""
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(result, f, indent=2, ensure_ascii=False)

    print(f"  ✓ JSON output written to: {output_path}")


def write_csv_summary(results: List[Dict], output_path: Path):
    """Write CSV summary of all results"""
    import csv

    output_path.parent.mkdir(parents=True, exist_ok=True)

    with open(output_path, 'w', newline='', encoding='utf-8') as f:
        fieldnames = [
            'app_name', 'category', 'level',
            'loc_precise_obs', 'loc_precise_claim',
            'loc_coarse_obs', 'loc_coarse_claim',
            'identifiers_obs', 'identifiers_claim',
            'device_id_obs', 'device_id_claim',
            'user_id_obs', 'user_id_claim',
            'contact_obs', 'contact_claim',
            'usage_obs', 'usage_claim',
            'diagnostics_obs', 'diagnostics_claim',
            'under_reporting_count', 'over_claiming_count',
            'discrepancy_count', 'under_reporting_flags'
        ]

        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()

        for result in results:
            app_info = result['app_info']
            obs = result['observed']
            clm = result['claimed']

            # Build list of under-reporting categories
            under_flags = [d['category'] for d in result['under_reporting']]

            row = {
                'app_name': app_info.get('app_name', 'Unknown'),
                'category': app_info.get('category', ''),
                'level': app_info.get('level', ''),

                'loc_precise_obs': obs.get('location_precise', False),
                'loc_precise_claim': clm.get('location_precise', False),
                'loc_coarse_obs': obs.get('location_coarse', False),
                'loc_coarse_claim': clm.get('location_coarse', False),

                'identifiers_obs': obs.get('identifiers', False),
                'identifiers_claim': clm.get('identifiers', False),
                'device_id_obs': obs.get('device_id', False),
                'device_id_claim': clm.get('device_id', False),
                'user_id_obs': obs.get('user_id', False),
                'user_id_claim': clm.get('user_id', False),

                'contact_obs': obs.get('contact_info', False),
                'contact_claim': clm.get('contact_info', False),

                'usage_obs': obs.get('usage_data', False),
                'usage_claim': clm.get('usage_data', False),

                'diagnostics_obs': obs.get('diagnostics', False),
                'diagnostics_claim': clm.get('diagnostics', False),

                'under_reporting_count': len(result['under_reporting']),
                'over_claiming_count': len(result['over_claiming']),
                'discrepancy_count': len(result['discrepancies']),
                'under_reporting_flags': ', '.join(under_flags) if under_flags else ''
            }

            writer.writerow(row)

    print(f"\n✓ CSV summary written to: {output_path}")


# ============================================================================
# MAIN FUNCTION
# ============================================================================

def main():
    parser = argparse.ArgumentParser(
        description="Compare observed app behavior vs Apple privacy labels",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Single app mode
  python scripts/compare_privacy.py \\
      --filtered-json "data_collection/travel2/top/airbnb/f_airbnb.json" \\
      --privacy-json "privacy_output/travel2/top/401626263_airbnb_privacy.json"

  # Batch mode (coming soon)
  python scripts/compare_privacy.py --category travel2 --level top --batch
        """
    )

    # Single app mode arguments
    parser.add_argument('--filtered-json',
                       help='Path to filtered network JSON (f_*.json)')
    parser.add_argument('--privacy-json',
                       help='Path to privacy label JSON (*_privacy.json)')

    # Batch mode arguments (future)
    parser.add_argument('--category',
                       help='App category (e.g., travel2, weather2)')
    parser.add_argument('--level',
                       help='Ranking level (top, middle, bottom)')
    parser.add_argument('--batch', action='store_true',
                       help='Enable batch processing mode')

    # Output arguments
    parser.add_argument('--output-dir', default='comparison_results',
                       help='Output directory (default: comparison_results/)')
    parser.add_argument('--format', choices=['json', 'csv', 'both'], default='json',
                       help='Output format (default: json)')

    args = parser.parse_args()

    # Validate arguments
    if not args.batch:
        if not args.filtered_json or not args.privacy_json:
            parser.error("Single app mode requires --filtered-json and --privacy-json")

        filtered_path = Path(args.filtered_json).expanduser().resolve()
        privacy_path = Path(args.privacy_json).expanduser().resolve()

        if not filtered_path.exists():
            parser.error(f"Filtered JSON not found: {filtered_path}")
        if not privacy_path.exists():
            parser.error(f"Privacy JSON not found: {privacy_path}")

        # Process single app
        print(f"\n{'='*60}")
        print(f"Privacy Label Comparison - Single App Mode")
        print(f"{'='*60}\n")

        # Parse both files
        network_result = parse_filtered_network_json(filtered_path)
        privacy_result = parse_privacy_label_json(privacy_path)

        # Compare
        comparison = compare_flags(
            network_result['observed'],
            privacy_result['claimed'],
            privacy_result['app_info'],
            network_result['detection_details']
        )

        # Output
        output_dir = Path(args.output_dir).expanduser().resolve()
        app_name = privacy_result['app_info']['app_name'].lower().replace(' ', '_')
        output_file = output_dir / f"{app_name}_comparison.json"

        write_json_output(comparison, output_file)

        print(f"\n{'='*60}")
        print("Summary")
        print(f"{'='*60}")
        print(f"App: {privacy_result['app_info']['app_name']}")
        print(f"Under-reporting cases: {len(comparison['under_reporting'])}")
        print(f"Over-claiming cases: {len(comparison['over_claiming'])}")

        if comparison['under_reporting']:
            print(f"\n⚠️  UNDER-REPORTING DETECTED:")
            for item in comparison['under_reporting']:
                print(f"  - {item['description']}")

        if network_result['observed'].get('sensitive_info'):
            print(f"\n🚨 CRITICAL: Password detected in network traffic!")

        print(f"\n✓ Complete! Results saved to: {output_file}\n")

    else:
        # Batch mode
        print(f"\n{'='*60}")
        print(f"Privacy Label Comparison - Batch Mode")
        print(f"{'='*60}\n")

        # Set up paths
        data_root = Path('data_collection').expanduser().resolve()
        privacy_root = Path('privacy_output').expanduser().resolve()
        output_dir = Path(args.output_dir).expanduser().resolve()

        # Find app pairs
        pairs = find_app_pairs(data_root, privacy_root, args.category, args.level)

        if not pairs:
            print("\n❌ No matching app pairs found!")
            return 1

        # Process each pair
        print(f"\n{'='*60}")
        print(f"Processing {len(pairs)} apps...")
        print(f"{'='*60}\n")

        all_results = []
        success_count = 0
        error_count = 0

        for i, (filtered_path, privacy_path, app_name) in enumerate(pairs, 1):
            print(f"\n[{i}/{len(pairs)}] Processing: {app_name}")
            print(f"{'─'*60}")

            try:
                # Parse both files
                network_result = parse_filtered_network_json(filtered_path)
                privacy_result = parse_privacy_label_json(privacy_path)

                # Compare
                comparison = compare_flags(
                    network_result['observed'],
                    privacy_result['claimed'],
                    privacy_result['app_info'],
                    network_result['detection_details']
                )

                all_results.append(comparison)
                success_count += 1

                # Write individual JSON if requested
                if args.format in ['json', 'both']:
                    app_name_safe = privacy_result['app_info']['app_name'].lower().replace(' ', '_').replace('/', '_')
                    category = privacy_result['app_info'].get('category', 'unknown')
                    level = privacy_result['app_info'].get('level', 'unknown')
                    json_dir = output_dir / category / level
                    json_file = json_dir / f"{app_name_safe}_comparison.json"
                    write_json_output(comparison, json_file)

            except Exception as e:
                print(f"  ❌ ERROR: {str(e)}")
                error_count += 1
                continue

        # Generate CSV summary
        if args.format in ['csv', 'both']:
            csv_file = output_dir / "comparison_summary.csv"
            write_csv_summary(all_results, csv_file)

        # Print overall statistics
        print(f"\n{'='*60}")
        print(f"Batch Processing Complete")
        print(f"{'='*60}")
        print(f"  Total apps: {len(pairs)}")
        print(f"  ✓ Successful: {success_count}")
        print(f"  ✗ Errors: {error_count}")

        # Aggregate statistics
        total_under_reporting = sum(len(r['under_reporting']) for r in all_results)
        apps_with_under_reporting = sum(1 for r in all_results if r['under_reporting'])

        total_over_claiming = sum(len(r['over_claiming']) for r in all_results)
        apps_with_over_claiming = sum(1 for r in all_results if r['over_claiming'])

        print(f"\n{'='*60}")
        print(f"Privacy Label Analysis Summary")
        print(f"{'='*60}")
        print(f"  Apps with under-reporting: {apps_with_under_reporting}/{success_count}")
        print(f"  Total under-reporting cases: {total_under_reporting}")
        print(f"  Apps with over-claiming: {apps_with_over_claiming}/{success_count}")
        print(f"  Total over-claiming cases: {total_over_claiming}")

        # Show apps with under-reporting (CRITICAL)
        if apps_with_under_reporting > 0:
            print(f"\n🚨 APPS WITH UNDER-REPORTING:")
            for r in all_results:
                if r['under_reporting']:
                    print(f"  • {r['app_info']['app_name']}")
                    for item in r['under_reporting']:
                        print(f"    - {item['category']}: {item['description']}")

        # Category breakdown
        category_stats = {}
        for r in all_results:
            cat = r['app_info'].get('category', 'unknown')
            if cat not in category_stats:
                category_stats[cat] = {'total': 0, 'under_reporting': 0, 'over_claiming': 0}
            category_stats[cat]['total'] += 1
            if r['under_reporting']:
                category_stats[cat]['under_reporting'] += 1
            if r['over_claiming']:
                category_stats[cat]['over_claiming'] += 1

        print(f"\n{'='*60}")
        print(f"By Category")
        print(f"{'='*60}")
        for cat, stats in sorted(category_stats.items()):
            print(f"  {cat}:")
            print(f"    Total apps: {stats['total']}")
            print(f"    Under-reporting: {stats['under_reporting']}")
            print(f"    Over-claiming: {stats['over_claiming']}")

        if args.format in ['csv', 'both']:
            print(f"\n✓ Full results available in: {output_dir}/comparison_summary.csv")

        print()

    return 0


if __name__ == "__main__":
    exit(main())
