"""
OSS Game Engine Maintainability Analysis
Research Questions:
- RQ1 (Temporal): How has code maintainability evolved over time in popular OSS game engines?
- RQ2 (Cross-sectional): How do community engagement indicators differ between engines with high vs. low maintainability?
"""

import pandas as pd

# Add project root to path for imports
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../..')))
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from scipy import stats
from scipy.stats import pearsonr, spearmanr, mannwhitneyu, ttest_ind
import warnings
warnings.filterwarnings('ignore')

# Set style for publication-quality plots
plt.style.use('seaborn-v0_8-darkgrid')
sns.set_palette("husl")
plt.rcParams['figure.figsize'] = (12, 8)
plt.rcParams['font.size'] = 11
plt.rcParams['axes.titlesize'] = 14
plt.rcParams['axes.labelsize'] = 12
plt.rcParams['xtick.labelsize'] = 10
plt.rcParams['ytick.labelsize'] = 10

# Create output directory
import os
os.makedirs('analysis_results', exist_ok=True)

print("="*80)
print("OSS GAME ENGINE MAINTAINABILITY ANALYSIS")
print("="*80)

# ============================================================================
# PART 1: DATA LOADING AND VALIDATION
# ============================================================================

print("\n" + "="*80)
print("PART 1: DATA LOADING AND VALIDATION")
print("="*80)

# Load datasets
rq1_df = pd.read_csv('outputs/master_rq1_temporal.csv')
rq2_df = pd.read_csv('outputs/master_rq2_cross_sectional.csv')

print("\n--- RQ1 Temporal Dataset ---")
print(f"Shape: {rq1_df.shape}")
print(f"Columns: {list(rq1_df.columns)}")
print(f"\nFirst few rows:")
print(rq1_df.head())
print(f"\nSummary statistics:")
print(rq1_df.describe())
print(f"\nMissing values:")
print(rq1_df.isnull().sum()[rq1_df.isnull().sum() > 0])

print("\n--- RQ2 Cross-Sectional Dataset ---")
print(f"Shape: {rq2_df.shape}")
print(f"Columns: {list(rq2_df.columns)}")
print(f"\nFirst few rows:")
print(rq2_df.head())
print(f"\nSummary statistics:")
print(rq2_df.describe())
print(f"\nMissing values:")
print(rq2_df.isnull().sum()[rq2_df.isnull().sum() > 0])

# ============================================================================
# PART 2: RQ1 TEMPORAL ANALYSIS
# ============================================================================

print("\n" + "="*80)
print("PART 2: RQ1 TEMPORAL ANALYSIS")
print("="*80)

# Try to install pymannkendall if not available
try:
    import pymannkendall as mk
except ImportError:
    print("\nInstalling pymannkendall...")
    import subprocess
    subprocess.check_call(['pip', 'install', 'pymannkendall'])
    import pymannkendall as mk

# 2.1 Trend Analysis
print("\n--- 2.1 Mann-Kendall Trend Tests and Linear Regression ---")

engines = rq1_df['engine'].unique()
rq1_results = []

for engine in engines:
    print(f"\n{'='*60}")
    print(f"Engine: {engine}")
    print(f"{'='*60}")

    engine_data = rq1_df[rq1_df['engine'] == engine].sort_values('release_date')
    engine_data['version_num'] = range(len(engine_data))

    metrics = ['sig_stars', 'technical_debt_days', 'debt_ratio']

    for metric in metrics:
        values = engine_data[metric].values
        version_nums = engine_data['version_num'].values

        # Mann-Kendall trend test
        mk_result = mk.original_test(values)

        # Linear regression
        slope, intercept, r_value, p_value_lr, std_err = stats.linregress(version_nums, values)

        print(f"\n{metric}:")
        print(f"  Mann-Kendall: tau={mk_result.Tau:.4f}, p-value={mk_result.p:.4f}, trend={mk_result.trend}")
        print(f"  Linear Regression: slope={slope:.4f}, R²={r_value**2:.4f}, p-value={p_value_lr:.4f}")

        if mk_result.p < 0.05:
            if mk_result.Tau > 0:
                interpretation = "Significant upward trend"
            else:
                interpretation = "Significant downward trend"
        else:
            interpretation = "No significant trend"

        print(f"  Interpretation: {interpretation}")

        rq1_results.append({
            'engine': engine,
            'metric': metric,
            'mk_tau': mk_result.Tau,
            'mk_p_value': mk_result.p,
            'mk_trend': mk_result.trend,
            'lr_slope': slope,
            'lr_intercept': intercept,
            'lr_r_squared': r_value**2,
            'lr_p_value': p_value_lr,
            'interpretation': interpretation
        })

# Save RQ1 statistical results
rq1_stats_df = pd.DataFrame(rq1_results)
rq1_stats_df.to_csv('analysis_results/rq1_statistics.csv', index=False)
print(f"\n✓ Saved RQ1 statistics to analysis_results/rq1_statistics.csv")

# 2.2 Community Growth Correlation
print("\n--- 2.2 Community Growth Correlations ---")

correlation_results = []

for engine in engines:
    print(f"\n{'='*60}")
    print(f"Engine: {engine}")
    print(f"{'='*60}")

    engine_data = rq1_df[rq1_df['engine'] == engine].sort_values('release_date')

    maintainability_metrics = ['sig_stars', 'technical_debt_days', 'debt_ratio']
    community_metrics = ['stars', 'contributors', 'commits', 'issues_created', 'prs_merged']

    # Calculate correlations
    for maint_metric in maintainability_metrics:
        for comm_metric in community_metrics:
            pearson_corr, pearson_p = pearsonr(engine_data[maint_metric], engine_data[comm_metric])
            spearman_corr, spearman_p = spearmanr(engine_data[maint_metric], engine_data[comm_metric])

            correlation_results.append({
                'engine': engine,
                'maintainability_metric': maint_metric,
                'community_metric': comm_metric,
                'pearson_r': pearson_corr,
                'pearson_p': pearson_p,
                'spearman_rho': spearman_corr,
                'spearman_p': spearman_p
            })

            print(f"{maint_metric} vs {comm_metric}:")
            print(f"  Pearson: r={pearson_corr:.4f}, p={pearson_p:.4f}")
            print(f"  Spearman: ρ={spearman_corr:.4f}, p={spearman_p:.4f}")

    # Create correlation matrix for this engine
    all_metrics = maintainability_metrics + community_metrics
    corr_matrix = engine_data[all_metrics].corr()

    plt.figure(figsize=(12, 10))
    sns.heatmap(corr_matrix, annot=True, fmt='.3f', cmap='coolwarm', center=0,
                square=True, linewidths=1, cbar_kws={"shrink": 0.8})
    plt.title(f'Correlation Matrix: {engine}\nMaintainability vs Community Metrics', fontsize=14, fontweight='bold')
    plt.tight_layout()
    plt.savefig(f'analysis_results/rq1_correlation_heatmap_{engine.replace("/", "_")}.png', dpi=300, bbox_inches='tight')
    plt.close()
    print(f"\n✓ Saved correlation heatmap for {engine}")

# Save correlation results
corr_df = pd.DataFrame(correlation_results)
corr_df.to_csv('analysis_results/rq1_correlations.csv', index=False)
print(f"\n✓ Saved RQ1 correlations to analysis_results/rq1_correlations.csv")

# 2.3 RQ1 Visualizations
print("\n--- 2.3 RQ1 Visualizations ---")

# Time series plots for maintainability evolution
fig, axes = plt.subplots(3, 1, figsize=(14, 12))
fig.suptitle('Evolution of Code Maintainability Over Time', fontsize=16, fontweight='bold', y=0.995)

for idx, engine in enumerate(engines):
    engine_data = rq1_df[rq1_df['engine'] == engine].sort_values('release_date')
    ax1 = axes[idx]
    ax2 = ax1.twinx()

    versions = engine_data['version'].values

    # Plot sig_stars on primary axis
    line1 = ax1.plot(versions, engine_data['sig_stars'], 'o-', color='#2E86AB',
                     linewidth=2.5, markersize=10, label='SIG Stars (Maintainability)')
    ax1.set_ylabel('SIG Stars', fontsize=12, color='#2E86AB', fontweight='bold')
    ax1.tick_params(axis='y', labelcolor='#2E86AB')
    ax1.set_ylim([0, 5.5])
    ax1.grid(True, alpha=0.3)

    # Plot technical_debt_days on secondary axis
    line2 = ax2.plot(versions, engine_data['technical_debt_days'], 's-', color='#A23B72',
                     linewidth=2.5, markersize=10, label='Technical Debt (days)')
    ax2.set_ylabel('Technical Debt (days)', fontsize=12, color='#A23B72', fontweight='bold')
    ax2.tick_params(axis='y', labelcolor='#A23B72')

    ax1.set_xlabel('Version', fontsize=12, fontweight='bold')
    ax1.set_title(f'{engine}', fontsize=13, fontweight='bold')

    # Combine legends
    lines = line1 + line2
    labels = [l.get_label() for l in lines]
    ax1.legend(lines, labels, loc='upper left', framealpha=0.9)

plt.tight_layout()
plt.savefig('analysis_results/rq1_maintainability_evolution.png', dpi=300, bbox_inches='tight')
plt.close()
print("✓ Saved maintainability evolution plot")

# Community growth plots
fig, axes = plt.subplots(3, 1, figsize=(14, 12))
fig.suptitle('Community Growth Over Time', fontsize=16, fontweight='bold', y=0.995)

for idx, engine in enumerate(engines):
    engine_data = rq1_df[rq1_df['engine'] == engine].sort_values('release_date')
    ax1 = axes[idx]
    ax2 = ax1.twinx()

    versions = engine_data['version'].values

    # Plot stars on primary axis
    line1 = ax1.plot(versions, engine_data['stars'], 'o-', color='#F18F01',
                     linewidth=2.5, markersize=10, label='Stars')
    ax1.set_ylabel('Stars', fontsize=12, color='#F18F01', fontweight='bold')
    ax1.tick_params(axis='y', labelcolor='#F18F01')
    ax1.grid(True, alpha=0.3)

    # Plot contributors on secondary axis
    line2 = ax2.plot(versions, engine_data['contributors'], 's-', color='#06A77D',
                     linewidth=2.5, markersize=10, label='Contributors')
    ax2.set_ylabel('Contributors', fontsize=12, color='#06A77D', fontweight='bold')
    ax2.tick_params(axis='y', labelcolor='#06A77D')

    ax1.set_xlabel('Version', fontsize=12, fontweight='bold')
    ax1.set_title(f'{engine}', fontsize=13, fontweight='bold')

    # Combine legends
    lines = line1 + line2
    labels = [l.get_label() for l in lines]
    ax1.legend(lines, labels, loc='upper left', framealpha=0.9)

plt.tight_layout()
plt.savefig('analysis_results/rq1_community_growth.png', dpi=300, bbox_inches='tight')
plt.close()
print("✓ Saved community growth plot")

# ============================================================================
# PART 3: RQ2 CROSS-SECTIONAL ANALYSIS
# ============================================================================

print("\n" + "="*80)
print("PART 3: RQ2 CROSS-SECTIONAL ANALYSIS")
print("="*80)

# 3.1 Correlation Analysis
print("\n--- 3.1 Correlation Analysis ---")

maintainability_metrics_rq2 = ['sig_stars', 'technical_debt_days', 'debt_ratio', 'code_smells']
community_metrics_rq2 = ['stars', 'contributors', 'commits', 'total_issues', 'total_prs', 'forks']

rq2_correlations = []

print("\nPearson and Spearman Correlations:")
print(f"{'='*80}")

for maint_metric in maintainability_metrics_rq2:
    for comm_metric in community_metrics_rq2:
        pearson_corr, pearson_p = pearsonr(rq2_df[maint_metric], rq2_df[comm_metric])
        spearman_corr, spearman_p = spearmanr(rq2_df[maint_metric], rq2_df[comm_metric])

        # Determine relationship type
        if abs(pearson_corr - spearman_corr) < 0.1:
            relationship_type = "Linear"
        else:
            relationship_type = "Monotonic non-linear"

        rq2_correlations.append({
            'maintainability_metric': maint_metric,
            'community_metric': comm_metric,
            'pearson_r': pearson_corr,
            'pearson_p': pearson_p,
            'spearman_rho': spearman_corr,
            'spearman_p': spearman_p,
            'relationship_type': relationship_type
        })

        print(f"\n{maint_metric} vs {comm_metric}:")
        print(f"  Pearson: r={pearson_corr:.4f}, p={pearson_p:.4f}")
        print(f"  Spearman: ρ={spearman_corr:.4f}, p={spearman_p:.4f}")
        print(f"  Relationship: {relationship_type}")

# Save RQ2 correlations
rq2_corr_df = pd.DataFrame(rq2_correlations)
rq2_corr_df.to_csv('analysis_results/rq2_correlations.csv', index=False)
print(f"\n✓ Saved RQ2 correlations to analysis_results/rq2_correlations.csv")

# 3.2 Comparative Statistics
print("\n--- 3.2 Comparative Statistics ---")

# Group by maintainability level
rq2_df['maintainability_group'] = rq2_df['sig_stars'].apply(lambda x: 'High' if x >= 4 else 'Low')

print("\nEngines by Maintainability Group:")
for group in ['High', 'Low']:
    engines_in_group = rq2_df[rq2_df['maintainability_group'] == group]['engine'].values
    print(f"  {group} quality: {', '.join(engines_in_group)}")

comparison_results = []

print("\nComparative Statistics by Maintainability Group:")
print(f"{'='*80}")

for metric in community_metrics_rq2:
    high_quality = rq2_df[rq2_df['maintainability_group'] == 'High'][metric]
    low_quality = rq2_df[rq2_df['maintainability_group'] == 'Low'][metric]

    print(f"\n{metric}:")
    print(f"  High quality: mean={high_quality.mean():.2f}, std={high_quality.std():.2f}")
    print(f"  Low quality: mean={low_quality.mean():.2f}, std={low_quality.std():.2f}")

    # Perform statistical tests
    if len(high_quality) > 1 and len(low_quality) > 1:
        # Check normality (Shapiro-Wilk test)
        _, p_high = stats.shapiro(high_quality) if len(high_quality) >= 3 else (None, 0)
        _, p_low = stats.shapiro(low_quality) if len(low_quality) >= 3 else (None, 0)

        # Use t-test if both are normal, otherwise Mann-Whitney U
        if p_high > 0.05 and p_low > 0.05:
            stat, p_value = ttest_ind(high_quality, low_quality)
            test_used = "t-test"
        else:
            stat, p_value = mannwhitneyu(high_quality, low_quality, alternative='two-sided')
            test_used = "Mann-Whitney U"

        print(f"  {test_used}: statistic={stat:.4f}, p-value={p_value:.4f}")

        if p_value < 0.05:
            print(f"  Result: Significant difference (p < 0.05)")
        else:
            print(f"  Result: No significant difference (p >= 0.05)")

        comparison_results.append({
            'metric': metric,
            'high_quality_mean': high_quality.mean(),
            'high_quality_std': high_quality.std(),
            'low_quality_mean': low_quality.mean(),
            'low_quality_std': low_quality.std(),
            'test_used': test_used,
            'test_statistic': stat,
            'p_value': p_value,
            'significant': p_value < 0.05
        })

# Save comparison results
comparison_df = pd.DataFrame(comparison_results)
comparison_df.to_csv('analysis_results/rq2_comparative_statistics.csv', index=False)
print(f"\n✓ Saved RQ2 comparative statistics to analysis_results/rq2_comparative_statistics.csv")

# Programming language comparison
print("\n--- Comparison by Programming Language ---")
print(f"{'='*80}")

# Add language information
language_map = {
    'bevyengine/bevy': 'Rust',
    'godotengine/godot': 'C++',
    'libgdx/libgdx': 'Java'
}
rq2_df['language'] = rq2_df['engine'].map(language_map)

print("\nKey metrics by programming language:")
for lang in ['Rust', 'C++', 'Java']:
    lang_data = rq2_df[rq2_df['language'] == lang].iloc[0]
    print(f"\n{lang} ({lang_data['engine']}):")
    print(f"  SIG Stars: {lang_data['sig_stars']:.1f}")
    print(f"  Technical Debt: {lang_data['technical_debt_days']:.2f} days")
    print(f"  Stars: {lang_data['stars']:,}")
    print(f"  Contributors: {lang_data['contributors']:,}")
    print(f"  Total Issues: {lang_data['total_issues']:,}")

# 3.3 RQ2 Visualizations
print("\n--- 3.3 RQ2 Visualizations ---")

# Correlation matrix heatmap
all_metrics_rq2 = maintainability_metrics_rq2 + community_metrics_rq2
corr_matrix_rq2 = rq2_df[all_metrics_rq2].corr()

plt.figure(figsize=(14, 12))
mask = np.triu(np.ones_like(corr_matrix_rq2, dtype=bool), k=1)
sns.heatmap(corr_matrix_rq2, annot=True, fmt='.3f', cmap='coolwarm', center=0,
            square=True, linewidths=1, cbar_kws={"shrink": 0.8}, mask=mask)
plt.title('RQ2 Cross-Sectional Correlation Matrix\nMaintainability vs Community Engagement',
          fontsize=14, fontweight='bold', pad=20)
plt.tight_layout()
plt.savefig('analysis_results/rq2_correlation_heatmap.png', dpi=300, bbox_inches='tight')
plt.close()
print("✓ Saved RQ2 correlation heatmap")

# Scatter plots with trend lines
scatter_pairs = [
    ('sig_stars', 'stars'),
    ('sig_stars', 'contributors'),
    ('technical_debt_days', 'total_issues'),
    ('debt_ratio', 'total_prs')
]

fig, axes = plt.subplots(2, 2, figsize=(16, 14))
fig.suptitle('RQ2: Maintainability vs Community Engagement Metrics', fontsize=16, fontweight='bold')

for idx, (x_metric, y_metric) in enumerate(scatter_pairs):
    ax = axes[idx // 2, idx % 2]

    # Create scatter plot
    for engine in rq2_df['engine']:
        engine_data = rq2_df[rq2_df['engine'] == engine]
        ax.scatter(engine_data[x_metric], engine_data[y_metric], s=300, alpha=0.7, label=engine)

    # Add regression line
    x = rq2_df[x_metric]
    y = rq2_df[y_metric]
    z = np.polyfit(x, y, 1)
    p = np.poly1d(z)
    x_line = np.linspace(x.min(), x.max(), 100)
    ax.plot(x_line, p(x_line), 'r--', alpha=0.5, linewidth=2)

    # Calculate R²
    r_squared = pearsonr(x, y)[0] ** 2

    ax.set_xlabel(x_metric.replace('_', ' ').title(), fontsize=12, fontweight='bold')
    ax.set_ylabel(y_metric.replace('_', ' ').title(), fontsize=12, fontweight='bold')
    ax.set_title(f'{x_metric.replace("_", " ").title()} vs {y_metric.replace("_", " ").title()}\nR² = {r_squared:.3f}',
                 fontsize=11, fontweight='bold')
    ax.legend(fontsize=9)
    ax.grid(True, alpha=0.3)

plt.tight_layout()
plt.savefig('analysis_results/rq2_scatter_plots.png', dpi=300, bbox_inches='tight')
plt.close()
print("✓ Saved RQ2 scatter plots")

# Comparative bar charts
fig, axes = plt.subplots(2, 2, figsize=(16, 12))
fig.suptitle('RQ2: Cross-Engine Comparison', fontsize=16, fontweight='bold')

comparison_metrics = [
    ('sig_stars', 'SIG Stars (Maintainability)', '#2E86AB'),
    ('stars', 'Stars (Popularity)', '#F18F01'),
    ('contributors', 'Contributors (Community Size)', '#06A77D'),
    ('technical_debt_days', 'Technical Debt (days)', '#A23B72')
]

for idx, (metric, label, color) in enumerate(comparison_metrics):
    ax = axes[idx // 2, idx % 2]

    engines_short = [e.split('/')[1] for e in rq2_df['engine']]
    values = rq2_df[metric].values

    bars = ax.bar(engines_short, values, color=color, alpha=0.7, edgecolor='black', linewidth=1.5)

    # Add value labels on bars
    for bar in bars:
        height = bar.get_height()
        ax.text(bar.get_x() + bar.get_width()/2., height,
                f'{height:.1f}' if height < 100 else f'{int(height):,}',
                ha='center', va='bottom', fontweight='bold')

    ax.set_ylabel(label, fontsize=12, fontweight='bold')
    ax.set_title(label, fontsize=13, fontweight='bold')
    ax.grid(True, axis='y', alpha=0.3)
    ax.set_xlabel('Game Engine', fontsize=12, fontweight='bold')

plt.tight_layout()
plt.savefig('analysis_results/rq2_comparative_bars.png', dpi=300, bbox_inches='tight')
plt.close()
print("✓ Saved RQ2 comparative bar charts")

# Grouped comparison (high vs low maintainability)
if len(rq2_df['maintainability_group'].unique()) > 1:
    fig, axes = plt.subplots(2, 3, figsize=(18, 10))
    fig.suptitle('Community Metrics by Maintainability Level', fontsize=16, fontweight='bold')

    for idx, metric in enumerate(community_metrics_rq2):
        ax = axes[idx // 3, idx % 3]

        grouped_data = rq2_df.groupby('maintainability_group')[metric].mean()

        bars = ax.bar(grouped_data.index, grouped_data.values,
                      color=['#2E86AB', '#A23B72'], alpha=0.7, edgecolor='black', linewidth=1.5)

        for bar in bars:
            height = bar.get_height()
            ax.text(bar.get_x() + bar.get_width()/2., height,
                    f'{int(height):,}',
                    ha='center', va='bottom', fontweight='bold', fontsize=10)

        ax.set_ylabel(metric.replace('_', ' ').title(), fontsize=11, fontweight='bold')
        ax.set_title(metric.replace('_', ' ').title(), fontsize=12, fontweight='bold')
        ax.grid(True, axis='y', alpha=0.3)
        ax.set_xlabel('Maintainability Level', fontsize=11, fontweight='bold')

    plt.tight_layout()
    plt.savefig('analysis_results/rq2_grouped_comparison.png', dpi=300, bbox_inches='tight')
    plt.close()
    print("✓ Saved RQ2 grouped comparison plot")

# ============================================================================
# PART 4: SUMMARY AND INTERPRETATION
# ============================================================================

print("\n" + "="*80)
print("PART 4: GENERATING SUMMARY REPORT")
print("="*80)

# Generate summary report
summary_report = """# OSS Game Engine Maintainability Analysis - Summary Report

## Executive Summary

This report presents a comprehensive analysis of code maintainability and community engagement
in open-source game engines, addressing two key research questions through temporal and
cross-sectional analyses.

---

## Research Questions

**RQ1 (Temporal):** How has code maintainability evolved over time in popular open-source
game engines, and does it correlate with community growth?

**RQ2 (Cross-sectional):** How do community engagement indicators differ between game engines
with high vs. low maintainability?

---

## Part 1: RQ1 Temporal Analysis - Key Findings

### 1.1 Maintainability Evolution by Engine

"""

# Add RQ1 findings for each engine
for engine in engines:
    engine_results = rq1_stats_df[rq1_stats_df['engine'] == engine]
    summary_report += f"\n#### {engine}\n\n"

    for metric in ['sig_stars', 'technical_debt_days', 'debt_ratio']:
        metric_result = engine_results[engine_results['metric'] == metric].iloc[0]
        summary_report += f"**{metric}:**\n"
        summary_report += f"- Mann-Kendall trend: {metric_result['mk_trend']} (tau={metric_result['mk_tau']:.4f}, p={metric_result['mk_p_value']:.4f})\n"
        summary_report += f"- Linear regression: slope={metric_result['lr_slope']:.4f}, R²={metric_result['lr_r_squared']:.4f}\n"
        summary_report += f"- Interpretation: {metric_result['interpretation']}\n\n"

summary_report += """
### 1.2 Community Growth Patterns

"""

# Add top correlations for each engine
for engine in engines:
    engine_corr = corr_df[corr_df['engine'] == engine]
    top_corr = engine_corr.nlargest(3, 'pearson_r')

    summary_report += f"\n#### {engine}\n\n"
    summary_report += "Strongest correlations between maintainability and community metrics:\n\n"

    for _, row in top_corr.iterrows():
        summary_report += f"- **{row['maintainability_metric']} ↔ {row['community_metric']}**: "
        summary_report += f"r={row['pearson_r']:.4f} (p={row['pearson_p']:.4f})\n"

    summary_report += "\n"

summary_report += """
### 1.3 Overall RQ1 Insights

- **Maintainability Trends:** Analyze the Mann-Kendall results to determine which engines
  showed improving or declining maintainability over time.

- **Community Growth:** Examine how community metrics (stars, contributors) evolved alongside
  maintainability changes.

- **Key Correlations:** Identify which community metrics show the strongest relationships
  with maintainability improvements.

---

## Part 2: RQ2 Cross-Sectional Analysis - Key Findings

### 2.1 Engine Comparison

"""

# Add RQ2 engine comparison
for _, row in rq2_df.iterrows():
    summary_report += f"\n#### {row['engine']} ({row['language']})\n\n"
    summary_report += f"**Maintainability Metrics:**\n"
    summary_report += f"- SIG Stars: {row['sig_stars']:.1f}/5.0\n"
    summary_report += f"- Technical Debt: {row['technical_debt_days']:.2f} days\n"
    summary_report += f"- Debt Ratio: {row['debt_ratio']:.1f}%\n"
    summary_report += f"- Code Smells: {int(row['code_smells'])}\n\n"
    summary_report += f"**Community Engagement:**\n"
    summary_report += f"- Stars: {int(row['stars']):,}\n"
    summary_report += f"- Contributors: {int(row['contributors']):,}\n"
    summary_report += f"- Total Issues: {int(row['total_issues']):,}\n"
    summary_report += f"- Total PRs: {int(row['total_prs']):,}\n\n"

summary_report += """
### 2.2 Strongest Correlations

"""

# Add top RQ2 correlations
top_rq2_corr = rq2_corr_df.nlargest(5, 'pearson_r', keep='all')
summary_report += "\nTop positive correlations between maintainability and community metrics:\n\n"

for _, row in top_rq2_corr.head(5).iterrows():
    summary_report += f"- **{row['maintainability_metric']} ↔ {row['community_metric']}**: "
    summary_report += f"r={row['pearson_r']:.4f} (p={row['pearson_p']:.4f}), "
    summary_report += f"Type: {row['relationship_type']}\n"

summary_report += """

### 2.3 High vs Low Maintainability Comparison

"""

# Add comparison statistics
if len(comparison_results) > 0:
    summary_report += "\nComparison of community metrics between high and low maintainability engines:\n\n"

    for result in comparison_results:
        summary_report += f"**{result['metric']}:**\n"
        summary_report += f"- High quality: {result['high_quality_mean']:.2f} ± {result['high_quality_std']:.2f}\n"
        summary_report += f"- Low quality: {result['low_quality_mean']:.2f} ± {result['low_quality_std']:.2f}\n"
        summary_report += f"- Test: {result['test_used']}, p-value={result['p_value']:.4f}\n"
        summary_report += f"- Significant difference: {'Yes' if result['significant'] else 'No'}\n\n"

summary_report += """
### 2.4 Programming Language Insights

Compare the three engines by their primary programming languages (Rust, C++, Java) to identify
any patterns related to language choice and maintainability/community engagement.

---

## Part 3: Overall Insights and Conclusions

### 3.1 Relationship Between Community and Maintainability

Analyze the correlation patterns from both RQ1 and RQ2 to determine:

1. **Does community engagement relate to code maintainability?**
   - Examine correlation strengths and statistical significance
   - Consider temporal patterns vs. cross-sectional comparisons

2. **Do OSS community practices improve code quality?**
   - Look at engines with growing communities and their maintainability trends
   - Compare high-engagement vs. low-engagement engines

### 3.2 Notable Patterns

- **Temporal Patterns (RQ1):** Identify consistent trends across engines
- **Cross-sectional Patterns (RQ2):** Highlight differences between current engine states
- **Unexpected Findings:** Note any counterintuitive results

### 3.3 Recommendations for Future Research

1. Expand temporal analysis with more version data points
2. Include additional community metrics (code review practices, response times)
3. Analyze commit-level data for deeper insights into maintenance practices
4. Include qualitative analysis of community governance and processes

---

## Appendix: Data Files Generated

1. **rq1_statistics.csv** - Mann-Kendall and linear regression results for temporal trends
2. **rq1_correlations.csv** - Correlation analysis between maintainability and community metrics (temporal)
3. **rq2_correlations.csv** - Correlation analysis for cross-sectional data
4. **rq2_comparative_statistics.csv** - Statistical comparison of high vs low maintainability engines

## Appendix: Visualizations Generated

1. **rq1_maintainability_evolution.png** - Time series of maintainability metrics
2. **rq1_community_growth.png** - Time series of community metrics
3. **rq1_correlation_heatmap_[engine].png** - Correlation matrices for each engine
4. **rq2_correlation_heatmap.png** - Overall correlation matrix for cross-sectional data
5. **rq2_scatter_plots.png** - Scatter plots with regression lines
6. **rq2_comparative_bars.png** - Bar charts comparing engines
7. **rq2_grouped_comparison.png** - Comparison by maintainability level

---

*Report generated using statistical analysis with Python (pandas, scipy, matplotlib, seaborn)*
*Significance level: α = 0.05*
"""

# Save summary report
with open('analysis_results/summary_report.md', 'w') as f:
    f.write(summary_report)

print("✓ Saved summary report to analysis_results/summary_report.md")

print("\n" + "="*80)
print("ANALYSIS COMPLETE!")
print("="*80)
print("\nAll results have been saved to the 'analysis_results/' directory:")
print("  - rq1_statistics.csv")
print("  - rq1_correlations.csv")
print("  - rq2_correlations.csv")
print("  - rq2_comparative_statistics.csv")
print("  - summary_report.md")
print("  - Multiple visualization PNG files")
print("\n" + "="*80)
