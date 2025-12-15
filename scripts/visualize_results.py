#!/usr/bin/env python3
"""
Privacy Comparison Results Visualizer

Creates charts and plots from the comparison results to visualize:
- Under-reporting rates by category
- Detection vs claim rates
- Top offenders
- Trend analysis
"""

import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
import argparse
from pathlib import Path
from collections import Counter

# Set style
sns.set_style("whitegrid")
plt.rcParams['figure.figsize'] = (12, 6)
plt.rcParams['font.size'] = 10


def create_category_comparison_chart(df: pd.DataFrame, output_dir: Path):
    """Create bar chart comparing under-reporting across categories"""

    category_stats = df.groupby('category').agg({
        'app_name': 'count',
        'under_reporting_count': lambda x: (x > 0).sum()
    })

    category_stats.columns = ['Total Apps', 'Apps with Under-Reporting']
    category_stats['Under-Reporting Rate %'] = (
        category_stats['Apps with Under-Reporting'] / category_stats['Total Apps'] * 100
    ).round(1)

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(16, 6))

    # Chart 1: Absolute numbers
    x = range(len(category_stats))
    width = 0.35

    ax1.bar([i - width/2 for i in x], category_stats['Total Apps'],
            width, label='Total Apps', color='#3498db', alpha=0.8)
    ax1.bar([i + width/2 for i in x], category_stats['Apps with Under-Reporting'],
            width, label='With Under-Reporting', color='#e74c3c', alpha=0.8)

    ax1.set_xlabel('Category', fontweight='bold')
    ax1.set_ylabel('Number of Apps', fontweight='bold')
    ax1.set_title('Under-Reporting by Category (Absolute)', fontsize=14, fontweight='bold')
    ax1.set_xticks(x)
    ax1.set_xticklabels(category_stats.index, rotation=45, ha='right')
    ax1.legend()
    ax1.grid(axis='y', alpha=0.3)

    # Add value labels
    for i, (total, under) in enumerate(zip(category_stats['Total Apps'],
                                           category_stats['Apps with Under-Reporting'])):
        ax1.text(i - width/2, total + 0.5, str(int(total)), ha='center', va='bottom', fontsize=9)
        ax1.text(i + width/2, under + 0.5, str(int(under)), ha='center', va='bottom', fontsize=9)

    # Chart 2: Percentage
    bars = ax2.bar(x, category_stats['Under-Reporting Rate %'],
                   color='#e74c3c', alpha=0.8)

    ax2.set_xlabel('Category', fontweight='bold')
    ax2.set_ylabel('Under-Reporting Rate (%)', fontweight='bold')
    ax2.set_title('Under-Reporting Rate by Category', fontsize=14, fontweight='bold')
    ax2.set_xticks(x)
    ax2.set_xticklabels(category_stats.index, rotation=45, ha='right')
    ax2.set_ylim(0, 100)
    ax2.grid(axis='y', alpha=0.3)

    # Add percentage labels
    for i, (bar, pct) in enumerate(zip(bars, category_stats['Under-Reporting Rate %'])):
        ax2.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 2,
                f'{pct:.1f}%', ha='center', va='bottom', fontsize=10, fontweight='bold')

    plt.tight_layout()
    plt.savefig(output_dir / 'category_comparison.png', dpi=300, bbox_inches='tight')
    print(f"✓ Created: category_comparison.png")
    plt.close()


def create_level_comparison_chart(df: pd.DataFrame, output_dir: Path):
    """Create bar chart comparing under-reporting across ranking levels"""

    level_stats = df.groupby('level').agg({
        'app_name': 'count',
        'under_reporting_count': lambda x: (x > 0).sum()
    })

    level_order = ['top', 'middle', 'bottom']
    level_stats = level_stats.reindex(level_order)
    level_stats.columns = ['Total Apps', 'Apps with Under-Reporting']
    level_stats['Under-Reporting Rate %'] = (
        level_stats['Apps with Under-Reporting'] / level_stats['Total Apps'] * 100
    ).round(1)

    fig, ax = plt.subplots(figsize=(10, 6))

    x = range(len(level_stats))
    width = 0.35

    ax.bar([i - width/2 for i in x], level_stats['Total Apps'],
           width, label='Total Apps', color='#3498db', alpha=0.8)
    ax.bar([i + width/2 for i in x], level_stats['Apps with Under-Reporting'],
           width, label='With Under-Reporting', color='#e74c3c', alpha=0.8)

    ax.set_xlabel('Ranking Level', fontweight='bold', fontsize=12)
    ax.set_ylabel('Number of Apps', fontweight='bold', fontsize=12)
    ax.set_title('Under-Reporting by App Ranking Level', fontsize=14, fontweight='bold')
    ax.set_xticks(x)
    ax.set_xticklabels([l.capitalize() for l in level_stats.index])
    ax.legend(fontsize=11)
    ax.grid(axis='y', alpha=0.3)

    # Add value labels
    for i, (total, under, pct) in enumerate(zip(level_stats['Total Apps'],
                                                 level_stats['Apps with Under-Reporting'],
                                                 level_stats['Under-Reporting Rate %'])):
        ax.text(i - width/2, total + 1, str(int(total)), ha='center', va='bottom', fontsize=10)
        ax.text(i + width/2, under + 1, f'{int(under)}\n({pct:.1f}%)',
               ha='center', va='bottom', fontsize=10, fontweight='bold')

    plt.tight_layout()
    plt.savefig(output_dir / 'level_comparison.png', dpi=300, bbox_inches='tight')
    print(f"✓ Created: level_comparison.png")
    plt.close()


def create_violation_types_chart(df: pd.DataFrame, output_dir: Path):
    """Create pie chart showing distribution of under-reported categories"""

    all_flags = []
    for flags in df['under_reporting_flags'].dropna():
        if flags:
            all_flags.extend([f.strip() for f in str(flags).split(',')])

    if not all_flags:
        print("⚠️  No under-reporting flags to visualize")
        return

    flag_counts = Counter(all_flags)

    # Create figure with two subplots
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(16, 7))

    # Pie chart
    colors = plt.cm.Set3(range(len(flag_counts)))
    wedges, texts, autotexts = ax1.pie(
        flag_counts.values(),
        labels=[f.replace('_', ' ').title() for f in flag_counts.keys()],
        autopct='%1.1f%%',
        colors=colors,
        startangle=90,
        textprops={'fontsize': 10}
    )

    for autotext in autotexts:
        autotext.set_color('white')
        autotext.set_fontweight('bold')

    ax1.set_title('Distribution of Under-Reported Categories',
                 fontsize=14, fontweight='bold', pad=20)

    # Bar chart
    sorted_flags = sorted(flag_counts.items(), key=lambda x: x[1], reverse=True)
    labels = [f.replace('_', ' ').title() for f, _ in sorted_flags]
    counts = [c for _, c in sorted_flags]

    bars = ax2.barh(range(len(sorted_flags)), counts, color=colors[:len(sorted_flags)])
    ax2.set_yticks(range(len(sorted_flags)))
    ax2.set_yticklabels(labels)
    ax2.set_xlabel('Number of Apps', fontweight='bold', fontsize=11)
    ax2.set_title('Under-Reported Categories (Count)', fontsize=14, fontweight='bold')
    ax2.grid(axis='x', alpha=0.3)

    # Add value labels
    for i, (bar, count) in enumerate(zip(bars, counts)):
        ax2.text(count + 0.5, i, str(count), va='center', fontweight='bold')

    plt.tight_layout()
    plt.savefig(output_dir / 'violation_types.png', dpi=300, bbox_inches='tight')
    print(f"✓ Created: violation_types.png")
    plt.close()


def create_observed_vs_claimed_chart(df: pd.DataFrame, output_dir: Path):
    """Create comparison chart showing observed vs claimed rates"""

    categories = {
        'Location\n(Precise)': ('loc_precise_obs', 'loc_precise_claim'),
        'Location\n(Coarse)': ('loc_coarse_obs', 'loc_coarse_claim'),
        'Identifiers': ('identifiers_obs', 'identifiers_claim'),
        'Device ID': ('device_id_obs', 'device_id_claim'),
        'User ID': ('user_id_obs', 'user_id_claim'),
        'Contact\nInfo': ('contact_obs', 'contact_claim'),
        'Usage\nData': ('usage_obs', 'usage_claim'),
        'Diagnostics': ('diagnostics_obs', 'diagnostics_claim')
    }

    observed_rates = []
    claimed_rates = []
    labels = []

    for label, (obs_col, claim_col) in categories.items():
        observed_pct = (df[obs_col].sum() / len(df) * 100)
        claimed_pct = (df[claim_col].sum() / len(df) * 100)

        observed_rates.append(observed_pct)
        claimed_rates.append(claimed_pct)
        labels.append(label)

    fig, ax = plt.subplots(figsize=(14, 8))

    x = range(len(labels))
    width = 0.35

    bars1 = ax.bar([i - width/2 for i in x], observed_rates, width,
                   label='Observed (Network Traffic)', color='#2ecc71', alpha=0.8)
    bars2 = ax.bar([i + width/2 for i in x], claimed_rates, width,
                   label='Claimed (Privacy Label)', color='#3498db', alpha=0.8)

    ax.set_xlabel('Privacy Category', fontweight='bold', fontsize=12)
    ax.set_ylabel('Percentage of Apps (%)', fontweight='bold', fontsize=12)
    ax.set_title('Observed vs Claimed Data Collection Rates',
                fontsize=15, fontweight='bold', pad=20)
    ax.set_xticks(x)
    ax.set_xticklabels(labels, fontsize=10)
    ax.set_ylim(0, 110)
    ax.legend(fontsize=11, loc='upper left')
    ax.grid(axis='y', alpha=0.3)

    # Add value labels
    for i, (obs, claim) in enumerate(zip(observed_rates, claimed_rates)):
        ax.text(i - width/2, obs + 2, f'{obs:.0f}%',
               ha='center', va='bottom', fontsize=9, fontweight='bold')
        ax.text(i + width/2, claim + 2, f'{claim:.0f}%',
               ha='center', va='bottom', fontsize=9, fontweight='bold')

        # Highlight significant gaps
        gap = claim - obs
        if gap > 10:  # Over-claiming by >10%
            ax.annotate('', xy=(i + width/2, claim), xytext=(i - width/2, obs),
                       arrowprops=dict(arrowstyle='<->', color='red', lw=1.5))

    plt.tight_layout()
    plt.savefig(output_dir / 'observed_vs_claimed.png', dpi=300, bbox_inches='tight')
    print(f"✓ Created: observed_vs_claimed.png")
    plt.close()


def create_top_offenders_chart(df: pd.DataFrame, output_dir: Path):
    """Create horizontal bar chart showing top apps with under-reporting"""

    top_offenders = df.nlargest(15, 'under_reporting_count')[
        ['app_name', 'category', 'under_reporting_count']
    ]

    if top_offenders['under_reporting_count'].max() == 0:
        print("⚠️  No apps with under-reporting to visualize")
        return

    fig, ax = plt.subplots(figsize=(12, 10))

    colors = plt.cm.Reds(top_offenders['under_reporting_count'] /
                         top_offenders['under_reporting_count'].max())

    y_pos = range(len(top_offenders))
    bars = ax.barh(y_pos, top_offenders['under_reporting_count'], color=colors)

    ax.set_yticks(y_pos)
    ax.set_yticklabels([f"{row['app_name']}\n({row['category']})"
                        for _, row in top_offenders.iterrows()], fontsize=9)
    ax.set_xlabel('Number of Under-Reporting Cases', fontweight='bold', fontsize=12)
    ax.set_title('Top 15 Apps with Most Under-Reporting',
                fontsize=14, fontweight='bold', pad=20)
    ax.grid(axis='x', alpha=0.3)

    # Add value labels
    for i, (bar, count) in enumerate(zip(bars, top_offenders['under_reporting_count'])):
        ax.text(count + 0.1, i, f'{int(count)} cases',
               va='center', fontweight='bold', fontsize=10)

    # Invert y-axis so highest is on top
    ax.invert_yaxis()

    plt.tight_layout()
    plt.savefig(output_dir / 'top_offenders.png', dpi=300, bbox_inches='tight')
    print(f"✓ Created: top_offenders.png")
    plt.close()


def create_heatmap(df: pd.DataFrame, output_dir: Path):
    """Create heatmap showing under-reporting patterns"""

    # Create pivot table: categories vs levels
    pivot = df.groupby(['category', 'level']).agg({
        'under_reporting_count': lambda x: (x > 0).sum() / len(x) * 100
    }).reset_index()

    pivot_wide = pivot.pivot(index='category', columns='level',
                             values='under_reporting_count')
    pivot_wide = pivot_wide[['top', 'middle', 'bottom']]  # Order columns

    fig, ax = plt.subplots(figsize=(10, 8))

    sns.heatmap(pivot_wide, annot=True, fmt='.1f', cmap='Reds',
                cbar_kws={'label': 'Under-Reporting Rate (%)'},
                linewidths=0.5, linecolor='white', ax=ax)

    ax.set_xlabel('Ranking Level', fontweight='bold', fontsize=12)
    ax.set_ylabel('Category', fontweight='bold', fontsize=12)
    ax.set_title('Under-Reporting Heatmap: Category × Ranking Level',
                fontsize=14, fontweight='bold', pad=20)
    ax.set_xticklabels(['Top', 'Middle', 'Bottom'], rotation=0)
    ax.set_yticklabels(ax.get_yticklabels(), rotation=0)

    plt.tight_layout()
    plt.savefig(output_dir / 'heatmap.png', dpi=300, bbox_inches='tight')
    print(f"✓ Created: heatmap.png")
    plt.close()


def create_summary_dashboard(df: pd.DataFrame, output_dir: Path):
    """Create a single summary dashboard with key metrics"""

    fig = plt.figure(figsize=(16, 10))
    gs = fig.add_gridspec(3, 3, hspace=0.3, wspace=0.3)

    # Big stats boxes
    total_apps = len(df)
    under_reporting_apps = len(df[df['under_reporting_count'] > 0])
    under_reporting_rate = (under_reporting_apps / total_apps * 100)

    # Box 1: Total apps
    ax1 = fig.add_subplot(gs[0, 0])
    ax1.text(0.5, 0.5, f'{total_apps}', ha='center', va='center',
            fontsize=60, fontweight='bold', color='#3498db')
    ax1.text(0.5, 0.15, 'Total Apps\nAnalyzed', ha='center', va='center',
            fontsize=14, fontweight='bold')
    ax1.axis('off')
    ax1.set_facecolor('#ecf0f1')

    # Box 2: Under-reporting apps
    ax2 = fig.add_subplot(gs[0, 1])
    ax2.text(0.5, 0.5, f'{under_reporting_apps}', ha='center', va='center',
            fontsize=60, fontweight='bold', color='#e74c3c')
    ax2.text(0.5, 0.15, 'Apps with\nUnder-Reporting', ha='center', va='center',
            fontsize=14, fontweight='bold')
    ax2.axis('off')
    ax2.set_facecolor('#ecf0f1')

    # Box 3: Under-reporting rate
    ax3 = fig.add_subplot(gs[0, 2])
    ax3.text(0.5, 0.5, f'{under_reporting_rate:.1f}%', ha='center', va='center',
            fontsize=60, fontweight='bold', color='#e67e22')
    ax3.text(0.5, 0.15, 'Under-Reporting\nRate', ha='center', va='center',
            fontsize=14, fontweight='bold')
    ax3.axis('off')
    ax3.set_facecolor('#ecf0f1')

    # Chart: By category
    ax4 = fig.add_subplot(gs[1, :2])
    category_stats = df.groupby('category').agg({
        'under_reporting_count': lambda x: (x > 0).sum()
    })
    category_stats = category_stats.sort_values('under_reporting_count', ascending=True)

    ax4.barh(range(len(category_stats)), category_stats['under_reporting_count'],
            color='#e74c3c', alpha=0.8)
    ax4.set_yticks(range(len(category_stats)))
    ax4.set_yticklabels(category_stats.index)
    ax4.set_xlabel('Apps with Under-Reporting', fontweight='bold')
    ax4.set_title('Under-Reporting by Category', fontweight='bold', fontsize=12)
    ax4.grid(axis='x', alpha=0.3)

    # Chart: Top violations
    ax5 = fig.add_subplot(gs[1, 2])
    all_flags = []
    for flags in df['under_reporting_flags'].dropna():
        if flags:
            all_flags.extend([f.strip() for f in str(flags).split(',')])

    if all_flags:
        flag_counts = Counter(all_flags).most_common(5)
        labels = [f.replace('_', ' ').title() for f, _ in flag_counts]
        counts = [c for _, c in flag_counts]

        ax5.barh(range(len(labels)), counts, color='#9b59b6', alpha=0.8)
        ax5.set_yticks(range(len(labels)))
        ax5.set_yticklabels(labels, fontsize=9)
        ax5.set_xlabel('Count', fontweight='bold')
        ax5.set_title('Top Violations', fontweight='bold', fontsize=12)
        ax5.invert_yaxis()
        ax5.grid(axis='x', alpha=0.3)

    # Chart: Observed vs Claimed (simplified)
    ax6 = fig.add_subplot(gs[2, :])

    obs_data = [
        df['identifiers_obs'].sum(),
        df['device_id_obs'].sum(),
        df['user_id_obs'].sum(),
        df['usage_obs'].sum(),
        df['contact_obs'].sum()
    ]

    claim_data = [
        df['identifiers_claim'].sum(),
        df['device_id_claim'].sum(),
        df['user_id_claim'].sum(),
        df['usage_claim'].sum(),
        df['contact_claim'].sum()
    ]

    x = range(5)
    width = 0.35

    ax6.bar([i - width/2 for i in x], obs_data, width,
           label='Observed', color='#2ecc71', alpha=0.8)
    ax6.bar([i + width/2 for i in x], claim_data, width,
           label='Claimed', color='#3498db', alpha=0.8)

    ax6.set_xticks(x)
    ax6.set_xticklabels(['Identifiers', 'Device ID', 'User ID', 'Usage Data', 'Contact Info'])
    ax6.set_ylabel('Number of Apps', fontweight='bold')
    ax6.set_title('Observed vs Claimed: Key Categories', fontweight='bold', fontsize=12)
    ax6.legend()
    ax6.grid(axis='y', alpha=0.3)

    fig.suptitle('Privacy Label Audit - Summary Dashboard',
                fontsize=16, fontweight='bold', y=0.98)

    plt.savefig(output_dir / 'summary_dashboard.png', dpi=300, bbox_inches='tight')
    print(f"✓ Created: summary_dashboard.png")
    plt.close()


def main():
    parser = argparse.ArgumentParser(description="Visualize privacy comparison results")
    parser.add_argument('--csv', default='comparison_results/comparison_summary.csv',
                       help='Path to comparison_summary.csv')
    parser.add_argument('--output-dir', default='comparison_results/charts',
                       help='Output directory for charts')

    args = parser.parse_args()

    csv_path = Path(args.csv).expanduser().resolve()
    output_dir = Path(args.output_dir).expanduser().resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    if not csv_path.exists():
        print(f"❌ CSV not found: {csv_path}")
        return 1

    print(f"\n{'='*60}")
    print("Privacy Comparison Results - Visualization")
    print(f"{'='*60}\n")
    print(f"Loading data from: {csv_path}")

    df = pd.read_csv(csv_path)

    print(f"Creating visualizations in: {output_dir}\n")

    # Create all charts
    create_summary_dashboard(df, output_dir)
    create_category_comparison_chart(df, output_dir)
    create_level_comparison_chart(df, output_dir)
    create_violation_types_chart(df, output_dir)
    create_observed_vs_claimed_chart(df, output_dir)
    create_top_offenders_chart(df, output_dir)
    create_heatmap(df, output_dir)

    print(f"\n{'='*60}")
    print("✓ All visualizations created successfully!")
    print(f"{'='*60}")
    print(f"\nCharts saved to: {output_dir}")
    print("\nGenerated files:")
    print("  • summary_dashboard.png - Overview with key metrics")
    print("  • category_comparison.png - Under-reporting by category")
    print("  • level_comparison.png - Under-reporting by ranking level")
    print("  • violation_types.png - Distribution of violation types")
    print("  • observed_vs_claimed.png - Observed vs claimed rates")
    print("  • top_offenders.png - Top apps with under-reporting")
    print("  • heatmap.png - Category × Level heatmap")
    print()

    return 0


if __name__ == "__main__":
    exit(main())
