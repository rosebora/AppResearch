#!/usr/bin/env python3
"""
Privacy Comparison Results Analyzer

Analyzes the CSV summary from compare_privacy.py and generates:
- Statistics summary
- Category breakdowns
- Under-reporting analysis
- Enhanced CSV with insights
"""

import pandas as pd
import argparse
from pathlib import Path
from collections import Counter


def load_results(csv_path: Path) -> pd.DataFrame:
    """Load results CSV"""
    return pd.read_csv(csv_path)


def generate_statistics(df: pd.DataFrame):
    """Generate and print statistics"""
    total_apps = len(df)

    # Under-reporting statistics
    apps_with_under_reporting = df[df['under_reporting_count'] > 0]
    under_reporting_total = df['under_reporting_count'].sum()

    # Over-claiming statistics
    apps_with_over_claiming = df[df['over_claiming_count'] > 0]
    over_claiming_total = df['over_claiming_count'].sum()

    print("\n" + "=" * 70)
    print("PRIVACY LABEL AUDIT - COMPREHENSIVE RESULTS")
    print("=" * 70)

    print(f"\n📊 OVERALL STATISTICS")
    print(f"{'─' * 70}")
    print(f"  Total apps analyzed: {total_apps}")
    print(f"  Apps with under-reporting: {len(apps_with_under_reporting)} ({len(apps_with_under_reporting)/total_apps*100:.1f}%)")
    print(f"  Apps with over-claiming: {len(apps_with_over_claiming)} ({len(apps_with_over_claiming)/total_apps*100:.1f}%)")
    print(f"  Total under-reporting cases: {under_reporting_total}")
    print(f"  Total over-claiming cases: {over_claiming_total}")

    # Category breakdown
    print(f"\n📂 BY CATEGORY")
    print(f"{'─' * 70}")
    category_stats = df.groupby('category').agg({
        'app_name': 'count',
        'under_reporting_count': ['sum', lambda x: (x > 0).sum()],
        'over_claiming_count': ['sum', lambda x: (x > 0).sum()]
    }).round(1)

    category_stats.columns = ['Total Apps', 'Under-Rep Total', 'Under-Rep Apps', 'Over-Claim Total', 'Over-Claim Apps']

    for category, row in category_stats.iterrows():
        print(f"\n  {category.upper()}:")
        print(f"    Total apps: {int(row['Total Apps'])}")
        print(f"    Under-reporting: {int(row['Under-Rep Apps'])}/{int(row['Total Apps'])} apps ({int(row['Under-Rep Total'])} cases)")
        print(f"    Over-claiming: {int(row['Over-Claim Apps'])}/{int(row['Total Apps'])} apps ({int(row['Over-Claim Total'])} cases)")

    # Level breakdown
    print(f"\n📊 BY RANKING LEVEL")
    print(f"{'─' * 70}")
    level_stats = df.groupby('level').agg({
        'app_name': 'count',
        'under_reporting_count': ['sum', lambda x: (x > 0).sum()],
        'over_claiming_count': ['sum', lambda x: (x > 0).sum()]
    }).round(1)

    level_stats.columns = ['Total Apps', 'Under-Rep Total', 'Under-Rep Apps', 'Over-Claim Total', 'Over-Claim Apps']

    for level, row in level_stats.iterrows():
        print(f"\n  {level.upper()}:")
        print(f"    Total apps: {int(row['Total Apps'])}")
        print(f"    Under-reporting: {int(row['Under-Rep Apps'])}/{int(row['Total Apps'])} apps ({int(row['Under-Rep Total'])} cases)")
        print(f"    Over-claiming: {int(row['Over-Claim Apps'])}/{int(row['Total Apps'])} apps ({int(row['Over-Claim Total'])} cases)")

    # Most common under-reporting types
    print(f"\n🚨 UNDER-REPORTING BY TYPE")
    print(f"{'─' * 70}")

    all_flags = []
    for flags in df['under_reporting_flags'].dropna():
        if flags:
            all_flags.extend([f.strip() for f in str(flags).split(',')])

    if all_flags:
        flag_counts = Counter(all_flags)
        print(f"  Most common under-reported categories:")
        for flag, count in flag_counts.most_common(10):
            percentage = (count / total_apps) * 100
            print(f"    • {flag}: {count} apps ({percentage:.1f}%)")
    else:
        print("  No under-reporting detected")

    # Worst offenders
    print(f"\n⚠️  TOP 10 APPS WITH MOST UNDER-REPORTING")
    print(f"{'─' * 70}")
    top_under = df.nlargest(10, 'under_reporting_count')[['app_name', 'category', 'under_reporting_count', 'under_reporting_flags']]

    if len(top_under) > 0 and top_under['under_reporting_count'].max() > 0:
        for idx, row in top_under.iterrows():
            if row['under_reporting_count'] > 0:
                print(f"  {row['under_reporting_count']} cases - {row['app_name']} ({row['category']})")
                if pd.notna(row['under_reporting_flags']):
                    print(f"    Categories: {row['under_reporting_flags']}")
    else:
        print("  No significant under-reporting cases found")

    # Detection rates by category
    print(f"\n📈 DETECTION RATES (Observed Data)")
    print(f"{'─' * 70}")

    detection_cols = {
        'Location (Precise)': 'loc_precise_obs',
        'Location (Coarse)': 'loc_coarse_obs',
        'Identifiers': 'identifiers_obs',
        'Device ID': 'device_id_obs',
        'User ID': 'user_id_obs',
        'Contact Info': 'contact_obs',
        'Usage Data': 'usage_obs',
        'Diagnostics': 'diagnostics_obs'
    }

    for name, col in detection_cols.items():
        detected = df[col].sum()
        percentage = (detected / total_apps) * 100
        print(f"  {name}: {detected}/{total_apps} apps ({percentage:.1f}%)")

    # Claim rates
    print(f"\n📝 CLAIM RATES (Privacy Labels)")
    print(f"{'─' * 70}")

    claim_cols = {
        'Location (Precise)': 'loc_precise_claim',
        'Location (Coarse)': 'loc_coarse_claim',
        'Identifiers': 'identifiers_claim',
        'Device ID': 'device_id_claim',
        'User ID': 'user_id_claim',
        'Contact Info': 'contact_claim',
        'Usage Data': 'usage_claim',
        'Diagnostics': 'diagnostics_claim'
    }

    for name, col in claim_cols.items():
        claimed = df[col].sum()
        percentage = (claimed / total_apps) * 100
        print(f"  {name}: {claimed}/{total_apps} apps ({percentage:.1f}%)")


def export_enhanced_csv(df: pd.DataFrame, output_path: Path):
    """Export enhanced CSV with additional analysis columns"""

    # Add analysis columns
    df['under_reporting_rate'] = (df['under_reporting_count'] / 8 * 100).round(1)  # 8 categories
    df['transparency_score'] = ((8 - df['under_reporting_count']) / 8 * 100).round(1)

    # Mark critical cases
    df['critical_issue'] = df.apply(
        lambda row: '🚨 CRITICAL' if row['under_reporting_count'] >= 3
        else ('⚠️ WARNING' if row['under_reporting_count'] > 0 else '✅ OK'),
        axis=1
    )

    # Sort by under-reporting count (descending)
    df_sorted = df.sort_values('under_reporting_count', ascending=False)

    # Save
    df_sorted.to_csv(output_path, index=False)
    print(f"\n✓ Enhanced CSV saved to: {output_path}")


def export_summary_report(df: pd.DataFrame, output_path: Path):
    """Export a summary report in markdown format"""

    with open(output_path, 'w', encoding='utf-8') as f:
        f.write("# Privacy Label Audit - Summary Report\n\n")

        # Executive summary
        total_apps = len(df)
        apps_with_under_reporting = len(df[df['under_reporting_count'] > 0])
        under_reporting_rate = (apps_with_under_reporting / total_apps * 100)

        f.write("## Executive Summary\n\n")
        f.write(f"- **Total Apps Analyzed**: {total_apps}\n")
        f.write(f"- **Apps with Under-Reporting**: {apps_with_under_reporting} ({under_reporting_rate:.1f}%)\n")
        f.write(f"- **Total Under-Reporting Cases**: {df['under_reporting_count'].sum()}\n")
        f.write(f"- **Average Transparency Score**: {df['transparency_score'].mean():.1f}%\n\n")

        # Key findings
        f.write("## Key Findings\n\n")

        # Most common issues
        all_flags = []
        for flags in df['under_reporting_flags'].dropna():
            if flags:
                all_flags.extend([f.strip() for f in str(flags).split(',')])

        if all_flags:
            flag_counts = Counter(all_flags)
            f.write("### Most Common Under-Reported Categories\n\n")
            for flag, count in flag_counts.most_common(5):
                percentage = (count / total_apps) * 100
                f.write(f"- **{flag}**: {count} apps ({percentage:.1f}%)\n")
            f.write("\n")

        # Top offenders
        f.write("### Apps with Significant Under-Reporting (3+ cases)\n\n")
        critical_apps = df[df['under_reporting_count'] >= 3].sort_values('under_reporting_count', ascending=False)

        if len(critical_apps) > 0:
            f.write("| App Name | Category | Under-Reporting Count | Categories |\n")
            f.write("|----------|----------|----------------------|------------|\n")

            for idx, row in critical_apps.iterrows():
                f.write(f"| {row['app_name']} | {row['category']} | {row['under_reporting_count']} | {row['under_reporting_flags']} |\n")
        else:
            f.write("*No apps with 3+ under-reporting cases.*\n")

        f.write("\n")

        # Category breakdown
        f.write("## By Category\n\n")
        category_stats = df.groupby('category').agg({
            'app_name': 'count',
            'under_reporting_count': lambda x: (x > 0).sum(),
            'transparency_score': 'mean'
        }).round(1)

        f.write("| Category | Total Apps | Apps with Under-Reporting | Avg Transparency Score |\n")
        f.write("|----------|------------|---------------------------|------------------------|\n")

        for category, row in category_stats.iterrows():
            f.write(f"| {category} | {int(row['app_name'])} | {int(row['under_reporting_count'])} | {row['transparency_score']:.1f}% |\n")

    print(f"✓ Summary report saved to: {output_path}")


def main():
    parser = argparse.ArgumentParser(description="Analyze privacy comparison results")
    parser.add_argument('--csv', default='comparison_results/comparison_summary.csv',
                       help='Path to comparison_summary.csv')
    parser.add_argument('--output-dir', default='comparison_results',
                       help='Output directory for analysis files')

    args = parser.parse_args()

    csv_path = Path(args.csv).expanduser().resolve()
    output_dir = Path(args.output_dir).expanduser().resolve()

    if not csv_path.exists():
        print(f"❌ CSV not found: {csv_path}")
        return 1

    print(f"Loading results from: {csv_path}")
    df = load_results(csv_path)

    # Generate statistics
    generate_statistics(df)

    # Export enhanced CSV
    enhanced_csv = output_dir / "comparison_summary_enhanced.csv"
    export_enhanced_csv(df, enhanced_csv)

    # Export summary report
    summary_report = output_dir / "SUMMARY_REPORT.md"
    export_summary_report(df, summary_report)

    print("\n" + "=" * 70)
    print("Analysis complete!")
    print("=" * 70)
    print(f"\nOutput files:")
    print(f"  • Enhanced CSV: {enhanced_csv}")
    print(f"  • Summary Report: {summary_report}")
    print()

    return 0


if __name__ == "__main__":
    exit(main())
