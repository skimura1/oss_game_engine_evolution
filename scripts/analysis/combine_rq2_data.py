"""
combine_rq2_data.py
Combine RQ2 cross-sectional GitHub metrics with SonarQube maintainability metrics and SIG data.

Merges:
- rq2_cross_sectional_metrics.csv (GitHub metrics)
- sqale_rq2_maintainability_metrics.csv (SonarQube SQALE metrics)
- *_Sig.json files (SIG maintainability ratings)

Output: rq2_combined_dataset.csv
"""

import os
import json
import glob
import pandas as pd

# Add project root to path for imports
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../..')))
from datetime import datetime

# File paths
OUTPUT_DIR = "outputs"
GITHUB_METRICS_FILE = os.path.join(OUTPUT_DIR, "rq2_cross_sectional_metrics.csv")
SQALE_METRICS_FILE = os.path.join(OUTPUT_DIR, "sqale_rq2_maintainability_metrics.csv")
COMBINED_OUTPUT_FILE = os.path.join(OUTPUT_DIR, "rq2_combined_dataset.csv")
SIG_FILES_PATTERN = "*_Sig.json"


def load_sig_data():
    """Load SIG data from JSON files."""
    print("\nLoading SIG data files...")

    # Find all SIG JSON files
    sig_files = glob.glob(SIG_FILES_PATTERN)

    if not sig_files:
        print("  ⚠️  No SIG files found")
        return pd.DataFrame()

    sig_data = []
    for sig_file in sig_files:
        # Extract engine name from filename (e.g., libgd_Sig.json -> libgdx/libgdx)
        filename = os.path.basename(sig_file)
        engine_short = filename.replace('_Sig.json', '')

        # Map short names to full repo names
        engine_mapping = {
            'libgd': 'libgdx/libgdx',
            'bevy': 'bevyengine/bevy',
            'godot': 'godotengine/godot',
        }

        engine = engine_mapping.get(engine_short, engine_short)

        with open(sig_file, 'r') as f:
            data = json.load(f)

        # Flatten the SIG data structure
        row = {
            'engine': engine,
            'sig_total_loc': data.get('total_loc'),
            'sig_low_risk_loc': data.get('loc_by_risk', {}).get('Low'),
            'sig_moderate_risk_loc': data.get('loc_by_risk', {}).get('Moderate'),
            'sig_high_risk_loc': data.get('loc_by_risk', {}).get('High'),
            'sig_very_high_risk_loc': data.get('loc_by_risk', {}).get('Very High'),
            'sig_low_risk_pct': data.get('pct_by_risk', {}).get('Low'),
            'sig_moderate_risk_pct': data.get('pct_by_risk', {}).get('Moderate'),
            'sig_high_risk_pct': data.get('pct_by_risk', {}).get('High'),
            'sig_very_high_risk_pct': data.get('pct_by_risk', {}).get('Very High'),
            'sig_stars': data.get('example_sig_like_stars'),
        }

        sig_data.append(row)
        print(f"  ✓ Loaded SIG data for {engine}")

    sig_df = pd.DataFrame(sig_data)
    return sig_df


def load_data():
    """Load all CSV files."""
    print("Loading data files...")

    # Load GitHub metrics
    if not os.path.exists(GITHUB_METRICS_FILE):
        raise FileNotFoundError(f"GitHub metrics file not found: {GITHUB_METRICS_FILE}")
    github_df = pd.read_csv(GITHUB_METRICS_FILE)
    print(f"  ✓ Loaded {len(github_df)} rows from GitHub metrics")

    # Load SQALE metrics
    if not os.path.exists(SQALE_METRICS_FILE):
        raise FileNotFoundError(f"SQALE metrics file not found: {SQALE_METRICS_FILE}")
    sqale_df = pd.read_csv(SQALE_METRICS_FILE)
    print(f"  ✓ Loaded {len(sqale_df)} rows from SonarQube SQALE metrics")

    # Load SIG data
    sig_df = load_sig_data()

    return github_df, sqale_df, sig_df


def merge_datasets(github_df, sqale_df, sig_df):
    """Merge all datasets on the engine column."""
    print("\nMerging datasets on 'engine' column...")

    # Merge GitHub and SQALE data (left join to keep all GitHub metrics even if SQALE is missing)
    combined_df = pd.merge(
        github_df,
        sqale_df,
        on='engine',
        how='left',
        suffixes=('_github', '_sqale')
    )

    # Merge with SIG data if available
    if not sig_df.empty:
        combined_df = pd.merge(
            combined_df,
            sig_df,
            on='engine',
            how='left'
        )
        print(f"  ✓ Merged SIG data")

    print(f"  ✓ Combined dataset has {len(combined_df)} rows and {len(combined_df.columns)} columns")

    # Handle duplicate collection_date columns
    if 'collection_date_github' in combined_df.columns and 'collection_date_sqale' in combined_df.columns:
        # Keep GitHub collection date as primary, rename SQALE one
        combined_df.rename(columns={
            'collection_date_github': 'github_collection_date',
            'collection_date_sqale': 'sqale_collection_date'
        }, inplace=True)
    elif 'collection_date' in combined_df.columns:
        combined_df.rename(columns={'collection_date': 'github_collection_date'}, inplace=True)

    return combined_df


def reorder_columns(df):
    """Organize columns in a logical order."""
    print("\nOrganizing columns...")

    # Define column order: engine first, then dates, then GitHub metrics, then SQALE metrics, then SIG metrics
    column_order = [
        'engine',
        'github_collection_date',
        'sqale_collection_date',
        # GitHub metrics
        'stars',
        'forks',
        'contributors',
        'commits',
        'total_issues',
        'open_issues',
        'closed_issues',
        'total_prs',
        'open_prs',
        # SQALE metrics
        'sqale_rating',
        'technical_debt_days',
        'debt_ratio',
        'code_smells',
        'ncloc',
        'complexity',
        'cognitive_complexity',
        'duplicated_lines_density',
        'status',
        # SIG metrics
        'sig_total_loc',
        'sig_low_risk_loc',
        'sig_moderate_risk_loc',
        'sig_high_risk_loc',
        'sig_very_high_risk_loc',
        'sig_low_risk_pct',
        'sig_moderate_risk_pct',
        'sig_high_risk_pct',
        'sig_very_high_risk_pct',
        'sig_stars',
    ]

    # Only include columns that exist in the dataframe
    available_columns = [col for col in column_order if col in df.columns]

    # Add any remaining columns not in our predefined order
    remaining_columns = [col for col in df.columns if col not in available_columns]
    final_order = available_columns + remaining_columns

    df = df[final_order]
    print(f"  ✓ Columns organized: {len(final_order)} total")

    return df


def add_derived_metrics(df):
    """Add derived/calculated metrics."""
    print("\nAdding derived metrics...")

    # Issue resolution rate
    if 'closed_issues' in df.columns and 'total_issues' in df.columns:
        df['issue_resolution_rate'] = df.apply(
            lambda row: (row['closed_issues'] / row['total_issues'] * 100)
            if row['total_issues'] > 0 else 0,
            axis=1
        ).round(2)
        print("  ✓ Added issue_resolution_rate")

    # PR merge rate (percentage of PRs that are merged vs total)
    # Note: This is an approximation since we don't have total PRs created

    # Technical debt per 1000 lines of code
    if 'technical_debt_days' in df.columns and 'ncloc' in df.columns:
        df['debt_per_1k_loc'] = df.apply(
            lambda row: (row['technical_debt_days'] / row['ncloc'] * 1000)
            if pd.notna(row['ncloc']) and row['ncloc'] > 0 else None,
            axis=1
        ).round(4)
        print("  ✓ Added debt_per_1k_loc")

    # Code smells per 1000 lines of code
    if 'code_smells' in df.columns and 'ncloc' in df.columns:
        df['smells_per_1k_loc'] = df.apply(
            lambda row: (row['code_smells'] / row['ncloc'] * 1000)
            if pd.notna(row['ncloc']) and row['ncloc'] > 0 else None,
            axis=1
        ).round(2)
        print("  ✓ Added smells_per_1k_loc")

    return df


def save_combined_data(df, output_file):
    """Save the combined dataset."""
    print(f"\nSaving combined dataset to {output_file}...")

    # Sort by engine name
    df = df.sort_values('engine')

    # Save to CSV
    df.to_csv(output_file, index=False)

    print(f"  ✓ Saved {len(df)} rows to {output_file}")

    return df


def print_summary(df):
    """Print summary statistics and preview."""
    print("\n" + "="*80)
    print("COMBINED DATASET SUMMARY")
    print("="*80)

    print(f"\nTotal engines: {len(df)}")
    print(f"Total columns: {len(df.columns)}")

    print("\nColumns:")
    for i, col in enumerate(df.columns, 1):
        null_count = df[col].isnull().sum()
        null_pct = (null_count / len(df) * 100) if len(df) > 0 else 0
        print(f"  {i:2d}. {col:30s} (missing: {null_count}/{len(df)} = {null_pct:.1f}%)")

    print("\n" + "="*80)
    print("PREVIEW OF DATA")
    print("="*80)
    print(df.to_string(index=False))

    # Check for missing SQALE data
    if 'sqale_rating' in df.columns:
        missing_sqale = df['sqale_rating'].isnull().sum()
        if missing_sqale > 0:
            print(f"\n⚠️  Warning: {missing_sqale} engines missing SonarQube metrics")
            print("   Engines without SQALE data:")
            for engine in df[df['sqale_rating'].isnull()]['engine']:
                print(f"     - {engine}")

    print("\n" + "="*80)
    print("QUICK INSIGHTS")
    print("="*80)

    if 'stars' in df.columns:
        print(f"\nMost starred: {df.loc[df['stars'].idxmax(), 'engine']}")
        print(f"  Stars: {df['stars'].max():,}")

    if 'commits' in df.columns:
        print(f"\nMost commits: {df.loc[df['commits'].idxmax(), 'engine']}")
        print(f"  Commits: {df['commits'].max():,}")

    if 'technical_debt_days' in df.columns:
        valid_debt = df[df['technical_debt_days'].notna()]
        if len(valid_debt) > 0:
            print(f"\nHighest technical debt: {valid_debt.loc[valid_debt['technical_debt_days'].idxmax(), 'engine']}")
            print(f"  Debt: {valid_debt['technical_debt_days'].max():.2f} days")
            print(f"\nLowest technical debt: {valid_debt.loc[valid_debt['technical_debt_days'].idxmin(), 'engine']}")
            print(f"  Debt: {valid_debt['technical_debt_days'].min():.2f} days")

    if 'sqale_rating' in df.columns:
        ratings = df['sqale_rating'].value_counts()
        print(f"\nSQALE Rating distribution:")
        for rating, count in ratings.items():
            print(f"  {rating}: {count}")


def main():
    """Main execution function."""
    print("\n" + "="*80)
    print("RQ2 DATA COMBINER")
    print("="*80)

    try:
        # Load data
        github_df, sqale_df, sig_df = load_data()

        # Merge datasets
        combined_df = merge_datasets(github_df, sqale_df, sig_df)

        # Add derived metrics
        combined_df = add_derived_metrics(combined_df)

        # Reorder columns
        combined_df = reorder_columns(combined_df)

        # Save combined data
        combined_df = save_combined_data(combined_df, COMBINED_OUTPUT_FILE)

        # Print summary
        print_summary(combined_df)

        print("\n✅ Success! Combined dataset created.")
        print(f"   Output file: {COMBINED_OUTPUT_FILE}")

    except FileNotFoundError as e:
        print(f"\n❌ Error: {e}")
        return 1
    except Exception as e:
        print(f"\n❌ Unexpected error: {e}")
        import traceback
        traceback.print_exc()
        return 1

    return 0


if __name__ == "__main__":
    exit(main())
