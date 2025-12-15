# iOS App Privacy Label Audit

**Empirical Analysis of Apple App Privacy "Nutrition Labels" Accuracy**

This research project analyzes the accuracy of Apple's App Privacy Labels by comparing what apps *claim* to collect (via privacy labels) against what they *actually* collect (via network traffic analysis).

## 🎯 Research Question

**Do iOS apps behave consistently with what they disclose in Apple's App Privacy Labels?**

## 📊 Key Findings

From our analysis of **119 iOS apps** across 6 categories:

- **50.4% of apps (60/119) exhibit under-reporting** - collecting data they don't disclose
- **126 total under-reporting violations** detected
- **Bottom-tier apps are worse offenders**: 71.8% under-report vs. 28.9% of top-tier apps
- **Most under-reported categories**: User IDs (25.2%), Passwords (25.2%), Device IDs (21.8%)

### By Category

| Category | Apps | Under-Reporting Rate | Transparency Score |
|----------|------|---------------------|-------------------|
| Books | 31 | 58.1% | 87.1% |
| Health & Fitness | 30 | 53.3% | 86.7% |
| Travel | 24 | 54.2% | 84.4% |
| Weather | 13 | 46.2% | 83.7% |
| News | 20 | 30.0% | 91.2% |

### Critical Gaps

- **Device IDs**: Detected in 100% of apps, claimed by 78.2% → **21.8% under-reporting**
- **User IDs**: Detected in 98.3% of apps, claimed by 73.9% → **24.4% under-reporting**
- **Location**: Massive over-claiming - only 5.9% send precise location, but 31.1% claim to

## 🔬 Methodology

### 1. Data Collection Pipeline

```
iOS Device with mitmproxy → Network Traffic (.dump files)
        ↓
App Store Metadata → Privacy Labels (JSON)
        ↓
Comparison & Analysis → Results
```

#### Network Traffic Capture
- Used mitmproxy to intercept HTTPS traffic
- Tested apps with controlled inputs (test accounts, locations, etc.)
- Saved raw traffic as `.dump` files

#### Privacy Label Collection
- Fetched official Apple privacy labels via iTunes Lookup API
- Fallback: HTML scraping from App Store pages
- Structured extraction of privacy "cards" and data types

### 2. Detection System

**Three-Stage Processing Pipeline:**

1. **`readable_json.py`** - Convert mitmproxy dumps to readable JSON
2. **`json_data_filter.py`** - Detect private data patterns using regex
3. **`excel_recording_data.py`** - Export to Excel for inspection

**Detected Patterns:**
- **PII**: Names, phone numbers, emails
- **Location**: GPS coordinates (with precision inference), ZIP codes, cities
- **Identifiers**: UUIDs, device info, advertising IDs
- **Credentials**: Passwords (flagged as CRITICAL)
- **Usage Data**: Interaction events, tracking domains

### 3. Comparison Analysis

**Boolean-Based Comparison:**

For each app, we generate boolean flags for 8 privacy categories:

**Observed (from network traffic):**
- `observed_location_precise` - Coordinates with 5+ decimal places
- `observed_location_coarse` - ZIP, city, or low-precision coords
- `observed_identifiers` - Any UUID/device identifier
- `observed_device_id` - Device-specific identifiers
- `observed_user_id` - User-specific identifiers
- `observed_contact_info` - Name, email, phone
- `observed_usage_data` - Analytics, tracking domains
- `observed_diagnostics` - Crash/performance data

**Claimed (from privacy labels):**
- Same categories extracted from Apple's privacy label JSON

**Discrepancy Detection:**
- **Under-reporting**: `observed=true, claimed=false` ⚠️ CRITICAL
- **Over-claiming**: `observed=false, claimed=true`

### 4. Location Precision Inference

Decimal places in GPS coordinates determine precision:
- **≥5 decimals** (e.g., `41.50353,-81.63809`) → Precise (~1 meter accuracy)
- **<5 decimals** (e.g., `41.5,-81.6`) → Coarse (city-level)
- **ZIP codes or city names** → Coarse

## 🛠️ Tools & Scripts

### Core Analysis Scripts

#### `scripts/compare_privacy.py`
Main comparison engine with single-app and batch processing modes.

**Single App Mode:**
```bash
python scripts/compare_privacy.py \
    --filtered-json "data_collection/travel2/top/airbnb/f_airbnb.json" \
    --privacy-json "privacy_output/travel2/top/401626263_airbnb_privacy.json"
```

**Batch Mode:**
```bash
# Process all apps in a category/level
python scripts/compare_privacy.py --category travel2 --level top --batch

# Process ALL apps
python scripts/compare_privacy.py --batch --format both
```

**Output:**
- Individual JSON files per app with detailed analysis
- CSV summary table with all apps
- Console output with statistics and critical findings

#### `scripts/analyze_results.py`
Statistical analysis and report generation.

```bash
python scripts/analyze_results.py \
    --csv comparison_results/comparison_summary.csv \
    --output-dir comparison_results
```

**Output:**
- Enhanced CSV with transparency scores
- Markdown summary report
- Statistics breakdown by category, level, violation type

#### `scripts/visualize_results.py`
Create charts and visualizations.

```bash
python scripts/visualize_results.py \
    --csv comparison_results/comparison_summary.csv \
    --output-dir comparison_results/charts
```

**Generates 7 charts:**
1. Summary dashboard with key metrics
2. Under-reporting by category (bar chart)
3. Under-reporting by ranking level
4. Violation type distribution (pie + bar)
5. Observed vs claimed comparison
6. Top offender apps
7. Heatmap (category × ranking level)

### Data Processing Pipeline

#### `scripts/readable_json.py`
Convert mitmproxy `.dump` files to readable JSON.

```bash
python scripts/readable_json.py input.dump output.json
```

#### `scripts/json_data_filter.py`
Scan JSON for private data patterns.

```bash
python scripts/json_data_filter.py input.json f_output.json
```

**Detection patterns include:**
- Phone: `3124012031`
- Email: `cwrutesting123@gmail.com`
- Location: `41.x, -81.x` (Cleveland coordinates)
- UUIDs: Standard UUID format
- Device info: iPhone model, iOS version

#### `scripts/excel_recording_data.py`
Convert filtered JSON to Excel workbook.

```bash
python scripts/excel_recording_data.py f_input.json output.xlsx
```

### Utility Scripts

#### `get_app_ids_from_csv.py`
Fetch App Store IDs from app names using iTunes Search API.

```bash
python get_app_ids_from_csv.py top100apps/travel2.csv us
# Output: travel2_with_ids.json
```

#### `fetch_privacy_labels.py`
Fetch Apple privacy labels for apps.

```bash
python fetch_privacy_labels.py \
    --ids-json travel2_with_ids.json \
    --out-root privacy_output \
    --country us \
    --delay 0.3
```

#### `scripts/match_tracker_radar.py`
Match domains against DuckDuckGo Tracker Radar database.

```bash
python scripts/match_tracker_radar.py \
    --app-json f_airbnb.json \
    --radar-dir tracker-radar \
    --out airbnb_tracker_match.json
```

**Provides:**
- Domain ownership (company names)
- Tracker categories (Analytics, Advertising, etc.)
- Prevalence scores
- Fingerprinting & cookie scores

## 📁 Project Structure

```
App Research/
├── README.md                          # This file
├── CLAUDE.md                          # Project documentation for AI assistants
│
├── get_app_ids_from_csv.py           # Fetch App Store IDs
├── fetch_privacy_labels.py           # Fetch privacy labels
│
├── scripts/
│   ├── readable_json.py              # Dump → JSON converter
│   ├── json_data_filter.py           # PII pattern detector
│   ├── excel_recording_data.py       # JSON → Excel converter
│   ├── compare_privacy.py            # Main comparison engine ⭐
│   ├── analyze_results.py            # Statistical analysis ⭐
│   ├── visualize_results.py          # Chart generation ⭐
│   ├── match_tracker_radar.py        # Tracker Radar integration
│   ├── process_apps.py               # Batch pipeline runner
│   └── topAppsExtractor.py           # Extract top apps from CSVs
│
├── data_collection/                   # Network traffic (NOT in repo - too large)
│   └── {category}/{level}/{app}/
│       ├── {app}.dump                # Raw mitmproxy dump
│       ├── {app}.json                # Readable JSON
│       └── f_{app}.json              # Filtered JSON ✓
│
├── privacy_output/                    # Privacy labels ✓
│   └── {category}/{level}/
│       └── {appid}_{slug}_privacy.json
│
├── comparison_results/                # Analysis outputs ✓
│   ├── comparison_summary.csv        # Main results table
│   ├── comparison_summary_enhanced.csv
│   ├── SUMMARY_REPORT.md             # Executive summary
│   ├── charts/                       # Visualizations
│   │   ├── summary_dashboard.png
│   │   ├── category_comparison.png
│   │   ├── observed_vs_claimed.png
│   │   └── ...
│   └── {category}/{level}/
│       └── {app}_comparison.json     # Per-app detailed results
│
├── top100apps/                        # App lists by category
│   └── {category}.csv
│
└── tracker-radar/                     # DuckDuckGo Tracker Radar dataset
    └── domains/{region}/{domain}.json
```

## 🚀 Getting Started

### Prerequisites

```bash
# Python 3.8+
python3 --version

# Create virtual environment
python3 -m venv .venv
source .venv/bin/activate  # macOS/Linux

# Install dependencies
pip install -r requirements.txt
```

### Dependencies

```
requests
beautifulsoup4
mitmproxy
openpyxl
tldextract
tqdm
pandas
matplotlib
seaborn
```

### Quick Start

1. **Analyze a single app:**
```bash
python scripts/compare_privacy.py \
    --filtered-json "data_collection/travel2/top/airbnb/f_airbnb.json" \
    --privacy-json "privacy_output/travel2/top/401626263_airbnb_privacy.json"
```

2. **Batch process all apps:**
```bash
python scripts/compare_privacy.py --batch --format both
```

3. **Generate analysis report:**
```bash
python scripts/analyze_results.py
```

4. **Create visualizations:**
```bash
python scripts/visualize_results.py
```

## 📈 Results & Outputs

### CSV Summary (`comparison_summary.csv`)

Columns include:
- App metadata (name, category, level)
- Observed booleans (8 privacy categories)
- Claimed booleans (8 privacy categories)
- Under-reporting count & flags
- Over-claiming count
- Discrepancy count

### Enhanced CSV (`comparison_summary_enhanced.csv`)

Additional columns:
- `transparency_score` - Percentage (0-100%)
- `under_reporting_rate` - Percentage of categories under-reported
- `critical_issue` - Flag (🚨 CRITICAL / ⚠️ WARNING / ✅ OK)

### Per-App JSON (`{app}_comparison.json`)

Detailed breakdown including:
- App info (ID, name, category, level)
- Observed flags
- Claimed flags
- Discrepancies array
- Under-reporting array (CRITICAL findings)
- Over-claiming array
- Detection details with evidence (counts, examples, paths)

### Summary Report (`SUMMARY_REPORT.md`)

Executive summary with:
- Overall statistics
- Top offenders
- Category breakdown
- Common violation types

### Visualizations (`.png` files)

Charts showing:
- Summary dashboard
- Category/level comparisons
- Violation type distributions
- Observed vs claimed gaps
- Heatmaps

## 🔍 Example Findings

### Case Study: Yuka - Food & Cosmetic Scanner

**Worst Offender (6 violations):**

| Category | Observed | Claimed | Status |
|----------|----------|---------|--------|
| Identifiers | ✅ | ❌ | 🚨 Under-reported |
| Device ID | ✅ | ❌ | 🚨 Under-reported |
| User ID | ✅ | ❌ | 🚨 Under-reported |
| Contact Info | ✅ | ❌ | 🚨 Under-reported |
| Passwords | ✅ | ❌ | 🚨 CRITICAL |
| Usage Data | ✅ | ✅ | ✅ Correct |

**Severity:** App transmitted passwords in network traffic and failed to disclose collection of identifiers and contact information.

### Case Study: Libby (Library eBook Reader)

**Privacy Label:** Minimal (only claims to collect Device ID and Product Interaction)

**Reality:** Detected User IDs, Device IDs, and Identifiers in network traffic.

**Status:** 3 under-reporting violations despite being a top-tier app from a reputable organization (OverDrive).

## 📊 Statistical Summary

### Overall Detection Rates

| Data Type | Observed in Traffic | Claimed in Labels | Gap |
|-----------|-------------------|-------------------|-----|
| Identifiers | 100.0% | 89.1% | -10.9% |
| Device ID | 100.0% | 78.2% | **-21.8%** ⚠️ |
| User ID | 98.3% | 73.9% | **-24.4%** ⚠️ |
| Usage Data | 98.3% | 87.4% | -10.9% |
| Contact Info | 42.0% | 57.1% | +15.1% |
| Diagnostics | 0.0% | 90.8% | +90.8% |
| Location (Precise) | 5.9% | 31.1% | +25.2% |
| Location (Coarse) | 4.2% | 42.9% | +38.7% |

**Key Insights:**
- **Negative gaps** = Under-reporting (apps collect but don't claim)
- **Positive gaps** = Over-claiming (apps claim but we didn't observe)
- **Identifiers are systematically under-reported**
- **Location is massively over-claimed** (possibly apps claim permission but don't use during testing)

### By App Ranking

| Ranking Level | Apps | Under-Reporting Rate |
|--------------|------|---------------------|
| Bottom (95-105) | 39 | **71.8%** ⚠️ |
| Middle (45-55) | 35 | 54.3% |
| Top (1-10) | 45 | **28.9%** ✅ |

**Conclusion:** Less popular apps are significantly less transparent about data collection.

## ⚠️ Limitations

### Data Collection Limitations
- **Test coverage**: Single test session per app may not trigger all data collection scenarios
- **Encrypted payloads**: Cannot analyze encrypted HTTPS bodies (only headers, URLs, metadata)
- **Hardcoded test data**: Detection patterns match specific test values (Cleveland coordinates, test emails, etc.)

### Analysis Limitations
- **UUID classification**: Heuristic-based distinction between user_id vs device_id may have errors
- **Location precision**: Decimal places ≠ guaranteed GPS accuracy
- **False positives**: "SE" pattern matches both "iPhone SE" and random occurrences of "SE" in text
- **Timing**: Apps may collect data at different times (background, on specific triggers)

### Label Interpretation
- **Apple's categories are broad**: "Identifiers" includes many sub-types
- **Purpose matters**: Same data collected for different purposes (Analytics vs Tracking)
- **Voluntary disclosure**: Privacy labels are self-reported by developers

## 🔮 Future Work

1. **Expand dataset**: Complete missing categories (Education, Weather partially complete)
2. **Tracker Radar integration**: Correlate with third-party tracker database
3. **Temporal analysis**: Multiple test sessions to detect timing-based collection
4. **UUID correlation**: Track same identifiers across apps and domains
5. **Purpose analysis**: Distinguish between data collection purposes
6. **Automated testing**: Selenium/Appium for consistent app interaction
7. **Crowdsourced validation**: Community verification of findings

## 📚 References

### Related Work
- **"Keeping Privacy Labels Honest"** - IndiaPaleAle et al. (Prior work on privacy label analysis)
- **DuckDuckGo Tracker Radar** - Third-party tracking database
- **Apple App Privacy Details** - Official documentation

### Tools Used
- **mitmproxy** - HTTPS traffic interception
- **iTunes Search API** - App metadata retrieval
- **App Store HTML scraping** - Privacy label extraction (fallback)

## 📄 License

This is an academic research project. Data collection was performed for research purposes on publicly available apps.

**Privacy Labels Data**: Sourced from Apple App Store (public information)
**Network Traffic**: Captured from apps running on researcher's own device with test accounts

## 👤 Author

**[Your Name]**
**[Your University]**
**[Course/Program]**

Research conducted under the supervision of **[Professor Name]**.

## 🙏 Acknowledgments

- Apple for providing the App Privacy Labels system
- DuckDuckGo for the Tracker Radar database
- mitmproxy project for the traffic interception tool
- Claude Code for development assistance

---

## 📞 Contact

For questions about this research:
- **Email**: [your email]
- **GitHub Issues**: [repository URL]/issues

---

**Last Updated**: December 2024
**Version**: 1.0
