#!/usr/bin/env python
"""
Create Master Dataset from RQ1 and RQ2 Metrics

This script combines all available metrics from different sources into unified master datasets:
- RQ1 Master: Temporal data with all metrics per version
- RQ2 Master: Cross-sectional data with all current metrics
- Combined Master: All data in one dataset with indicators

Usage:
    python create_master_dataset.py [options]

Examples:
    # Create all master datasets
    python create_master_dataset.py

    # Create only RQ1 master
    python create_master_dataset.py --rq1-only

    # Custom output directory
    python create_master_dataset.py --output-dir ./combined_data
"""

import argparse
import os
import sys
from pathlib import Path
from typing import Dict, List, Optional

import pandas as pd

# Add project root to path for imports
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../..')))


# ==============================================================================
# CONFIGURATION
# ==============================================================================

DEFAULT_OUTPUT_DIR = "outputs"

# RQ1 data sources
RQ1_SOURCES = {
    "github": "rq1_temporal_metrics.csv",
    "sqale": "sqale_rq1_maintainability_metrics.csv",
    "sig": "sig_rq1_complexity_metrics.csv",
}

# RQ2 data sources
RQ2_SOURCES = {
    "github": "rq2_cross_sectional_metrics.csv",
    "sqale": "sqale_rq2_maintainability_metrics.csv",
    "sig": "sig_rq2_complexity_metrics.csv",
}


# ==============================================================================
# DATA LOADING
# ==============================================================================

def load_data(file_path: str) -> Optional[pd.DataFrame]:
    """Load a CSV file and return DataFrame, or None if not found."""
    if not os.path.exists(file_path):
        print(f"⚠️  File not found: {file_path}")
        return None

    try:
        df = pd.read_csv(file_path)
        print(f"✅ Loaded {file_path}: {len(df)} rows, {len(df.columns)} columns")
        return df
    except Exception as e:
        print(f"❌ Error loading {file_path}: {e}")
        return None


# ==============================================================================
# RQ1 MASTER DATASET
# ==============================================================================

def create_rq1_master(output_dir: str, verbose: bool = True) -> Optional[pd.DataFrame]:
    """
    Create RQ1 master dataset by merging all temporal metrics.

    Merges on: engine + version

    Returns:
        Combined DataFrame or None if failed
    """
    if verbose:
        print(f"\n{'='*70}")
        print("Creating RQ1 Master Dataset (Temporal Analysis)")
        print(f"{'='*70}\n")

    # Load all RQ1 data sources
    datasets = {}
    for name, filename in RQ1_SOURCES.items():
        file_path = os.path.join(output_dir, filename)
        df = load_data(file_path)
        if df is not None:
            datasets[name] = df

    if not datasets:
        print("❌ No RQ1 datasets found!")
        return None

    # Start with GitHub metrics (most comprehensive)
    if "github" not in datasets:
        print("❌ GitHub metrics (base dataset) not found!")
        return None

    master = datasets["github"].copy()
    print(f"\n📊 Starting with GitHub metrics: {len(master)} records")

    # Merge SQALE/SonarQube maintainability metrics
    if "sqale" in datasets:
        sqale = datasets["sqale"]

        # Select relevant columns and rename to avoid conflicts
        sqale_cols = ['engine', 'version', 'sqale_rating', 'technical_debt_days',
                      'debt_ratio', 'code_smells', 'ncloc']
        sqale_subset = sqale[sqale_cols].copy()
        sqale_subset.rename(columns={'ncloc': 'sqale_ncloc'}, inplace=True)

        master = pd.merge(
            master,
            sqale_subset,
            on=['engine', 'version'],
            how='left'
        )
        print(f"   ✅ Merged SQALE metrics: {sqale_subset.shape[1]-2} new columns")

    # Merge SIG complexity metrics
    if "sig" in datasets:
        sig = datasets["sig"]

        # Select relevant columns
        sig_cols = ['engine', 'version', 'commit_hash', 'total_loc', 'loc_low',
                    'loc_moderate', 'loc_high', 'loc_very_high', 'pct_low',
                    'pct_moderate', 'pct_high', 'pct_very_high', 'sig_stars',
                    'num_functions', 'num_files']
        sig_subset = sig[sig_cols].copy()

        # Rename to avoid conflicts
        sig_subset.rename(columns={
            'total_loc': 'sig_total_loc',
            'num_files': 'sig_num_files'
        }, inplace=True)

        master = pd.merge(
            master,
            sig_subset,
            on=['engine', 'version'],
            how='left'
        )
        print(f"   ✅ Merged SIG complexity metrics: {sig_subset.shape[1]-2} new columns")

    # Add metadata
    master['data_type'] = 'RQ1_temporal'
    master['record_id'] = master['engine'] + '_' + master['version']

    # Sort by engine and release date
    master['release_date_dt'] = pd.to_datetime(master['release_date'])
    master = master.sort_values(['engine', 'release_date_dt'])
    master = master.drop('release_date_dt', axis=1)

    if verbose:
        print(f"\n✅ RQ1 Master Dataset created:")
        print(f"   Total records: {len(master)}")
        print(f"   Total columns: {len(master.columns)}")
        print(f"   Engines: {master['engine'].nunique()}")
        print(f"   Versions per engine: {master.groupby('engine').size().to_dict()}")

    return master


# ==============================================================================
# RQ2 MASTER DATASET
# ==============================================================================

def create_rq2_master(output_dir: str, verbose: bool = True) -> Optional[pd.DataFrame]:
    """
    Create RQ2 master dataset by merging all cross-sectional metrics.

    Merges on: engine

    Returns:
        Combined DataFrame or None if failed
    """
    if verbose:
        print(f"\n{'='*70}")
        print("Creating RQ2 Master Dataset (Cross-Sectional Analysis)")
        print(f"{'='*70}\n")

    # Load all RQ2 data sources
    datasets = {}
    for name, filename in RQ2_SOURCES.items():
        file_path = os.path.join(output_dir, filename)
        df = load_data(file_path)
        if df is not None:
            datasets[name] = df

    if not datasets:
        print("❌ No RQ2 datasets found!")
        return None

    # Start with GitHub metrics
    if "github" not in datasets:
        print("❌ GitHub metrics (base dataset) not found!")
        return None

    master = datasets["github"].copy()
    print(f"\n📊 Starting with GitHub metrics: {len(master)} records")

    # Merge SQALE/SonarQube maintainability metrics
    if "sqale" in datasets:
        sqale = datasets["sqale"]

        # Select relevant columns
        sqale_cols = ['engine', 'sqale_rating', 'technical_debt_days', 'debt_ratio',
                      'code_smells', 'ncloc', 'complexity', 'cognitive_complexity',
                      'duplicated_lines_density']
        available_cols = ['engine'] + [col for col in sqale_cols[1:] if col in sqale.columns]
        sqale_subset = sqale[available_cols].copy()

        # Rename to avoid conflicts
        sqale_subset.rename(columns={'ncloc': 'sqale_ncloc'}, inplace=True)

        master = pd.merge(
            master,
            sqale_subset,
            on='engine',
            how='left'
        )
        print(f"   ✅ Merged SQALE metrics: {len(available_cols)-1} new columns")

    # Merge SIG complexity metrics
    if "sig" in datasets:
        sig = datasets["sig"]

        # Select relevant columns
        sig_cols = ['engine', 'analysis_date', 'commit_hash', 'branch', 'total_loc',
                    'loc_low', 'loc_moderate', 'loc_high', 'loc_very_high',
                    'pct_low', 'pct_moderate', 'pct_high', 'pct_very_high',
                    'sig_stars', 'num_functions', 'num_files']
        sig_subset = sig[sig_cols].copy()

        # Rename to avoid conflicts
        sig_subset.rename(columns={
            'analysis_date': 'sig_analysis_date',
            'commit_hash': 'sig_commit_hash',
            'branch': 'sig_branch',
            'total_loc': 'sig_total_loc',
            'num_files': 'sig_num_files'
        }, inplace=True)

        master = pd.merge(
            master,
            sig_subset,
            on='engine',
            how='left'
        )
        print(f"   ✅ Merged SIG complexity metrics: {sig_subset.shape[1]-1} new columns")

    # Add metadata
    master['data_type'] = 'RQ2_cross_sectional'
    master['record_id'] = master['engine'] + '_current'

    # Sort by engine
    master = master.sort_values('engine')

    if verbose:
        print(f"\n✅ RQ2 Master Dataset created:")
        print(f"   Total records: {len(master)}")
        print(f"   Total columns: {len(master.columns)}")
        print(f"   Engines: {master['engine'].nunique()}")
        print(f"   Engines list: {list(master['engine'])}")

    return master


# ==============================================================================
# COMBINED MASTER DATASET
# ==============================================================================

def create_combined_master(rq1_master: pd.DataFrame, rq2_master: pd.DataFrame,
                          verbose: bool = True) -> Optional[pd.DataFrame]:
    """
    Create a combined master dataset with both RQ1 and RQ2 data.

    This creates a unified dataset where:
    - RQ1 records have temporal version data
    - RQ2 records have current state data
    - Common columns are aligned
    - Type indicators help distinguish data sources

    Returns:
        Combined DataFrame or None if failed
    """
    if verbose:
        print(f"\n{'='*70}")
        print("Creating Combined Master Dataset (RQ1 + RQ2)")
        print(f"{'='*70}\n")

    # Find common columns
    rq1_cols = set(rq1_master.columns)
    rq2_cols = set(rq2_master.columns)
    common_cols = rq1_cols.intersection(rq2_cols)

    if verbose:
        print(f"📊 Dataset info:")
        print(f"   RQ1 records: {len(rq1_master)}, columns: {len(rq1_cols)}")
        print(f"   RQ2 records: {len(rq2_master)}, columns: {len(rq2_cols)}")
        print(f"   Common columns: {len(common_cols)}")

    # Add version column to RQ2 if missing
    if 'version' not in rq2_master.columns:
        rq2_master_copy = rq2_master.copy()
        rq2_master_copy['version'] = 'current'
    else:
        rq2_master_copy = rq2_master.copy()

    # Concatenate datasets
    combined = pd.concat([rq1_master, rq2_master_copy], axis=0, ignore_index=True, sort=False)

    # Sort by engine and data type
    combined = combined.sort_values(['engine', 'data_type', 'release_date'],
                                   na_position='last')

    if verbose:
        print(f"\n✅ Combined Master Dataset created:")
        print(f"   Total records: {len(combined)}")
        print(f"   Total columns: {len(combined.columns)}")
        print(f"   RQ1 records: {(combined['data_type'] == 'RQ1_temporal').sum()}")
        print(f"   RQ2 records: {(combined['data_type'] == 'RQ2_cross_sectional').sum()}")
        print(f"   Engines: {combined['engine'].nunique()}")

    return combined


# ==============================================================================
# DATA QUALITY REPORT
# ==============================================================================

def generate_quality_report(df: pd.DataFrame, dataset_name: str) -> None:
    """Generate a data quality report for a dataset."""
    print(f"\n{'='*70}")
    print(f"Data Quality Report: {dataset_name}")
    print(f"{'='*70}\n")

    # Basic stats
    print(f"Dimensions: {df.shape[0]} rows × {df.shape[1]} columns")
    print(f"Memory usage: {df.memory_usage(deep=True).sum() / 1024**2:.2f} MB")

    # Missing data
    print(f"\n📊 Missing Data:")
    missing = df.isnull().sum()
    missing_pct = (missing / len(df)) * 100
    missing_df = pd.DataFrame({
        'Column': missing.index,
        'Missing': missing.values,
        'Percent': missing_pct.values
    })
    missing_df = missing_df[missing_df['Missing'] > 0].sort_values('Missing', ascending=False)

    if len(missing_df) > 0:
        print(missing_df.to_string(index=False))
    else:
        print("   ✅ No missing data!")

    # Data types
    print(f"\n📊 Data Types:")
    dtype_counts = df.dtypes.value_counts()
    for dtype, count in dtype_counts.items():
        print(f"   {dtype}: {count} columns")


# ==============================================================================
# SAVE DATASETS
# ==============================================================================

def save_dataset(df: pd.DataFrame, output_path: str, verbose: bool = True) -> bool:
    """Save dataset to CSV."""
    try:
        df.to_csv(output_path, index=False)
        if verbose:
            print(f"💾 Saved: {output_path}")
        return True
    except Exception as e:
        print(f"❌ Error saving {output_path}: {e}")
        return False


# ==============================================================================
# MAIN
# ==============================================================================

def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="Create master datasets from RQ1 and RQ2 metrics",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Create all master datasets
  python create_master_dataset.py

  # Create only RQ1 master
  python create_master_dataset.py --rq1-only

  # Create only RQ2 master
  python create_master_dataset.py --rq2-only

  # Custom output directory
  python create_master_dataset.py --output-dir ./data
        """
    )

    parser.add_argument(
        '--output-dir',
        type=str,
        default=DEFAULT_OUTPUT_DIR,
        help='Directory containing input CSV files and where output will be saved'
    )

    parser.add_argument(
        '--rq1-only',
        action='store_true',
        help='Create only RQ1 master dataset'
    )

    parser.add_argument(
        '--rq2-only',
        action='store_true',
        help='Create only RQ2 master dataset'
    )

    parser.add_argument(
        '--skip-quality-report',
        action='store_true',
        help='Skip data quality reports'
    )

    parser.add_argument(
        '--quiet',
        action='store_true',
        help='Reduce output verbosity'
    )

    args = parser.parse_args()

    verbose = not args.quiet
    output_dir = args.output_dir

    # Verify output directory exists
    if not os.path.exists(output_dir):
        print(f"❌ Output directory not found: {output_dir}")
        sys.exit(1)

    if verbose:
        print(f"\n{'='*70}")
        print("Master Dataset Creation")
        print(f"{'='*70}")
        print(f"\nInput/Output directory: {output_dir}\n")

    # Create datasets based on flags
    rq1_master = None
    rq2_master = None

    if not args.rq2_only:
        rq1_master = create_rq1_master(output_dir, verbose)
        if rq1_master is not None:
            output_path = os.path.join(output_dir, "master_rq1_temporal.csv")
            if save_dataset(rq1_master, output_path, verbose):
                if not args.skip_quality_report:
                    generate_quality_report(rq1_master, "RQ1 Temporal Master")

    if not args.rq1_only:
        rq2_master = create_rq2_master(output_dir, verbose)
        if rq2_master is not None:
            output_path = os.path.join(output_dir, "master_rq2_cross_sectional.csv")
            if save_dataset(rq2_master, output_path, verbose):
                if not args.skip_quality_report:
                    generate_quality_report(rq2_master, "RQ2 Cross-Sectional Master")

    # Create combined master if both exist
    if rq1_master is not None and rq2_master is not None and not (args.rq1_only or args.rq2_only):
        combined_master = create_combined_master(rq1_master, rq2_master, verbose)
        if combined_master is not None:
            output_path = os.path.join(output_dir, "master_combined_all.csv")
            if save_dataset(combined_master, output_path, verbose):
                if not args.skip_quality_report:
                    generate_quality_report(combined_master, "Combined Master (RQ1 + RQ2)")

    if verbose:
        print(f"\n{'='*70}")
        print("✅ Master dataset creation complete!")
        print(f"{'='*70}\n")
        print("Output files:")
        if rq1_master is not None:
            print(f"  📄 master_rq1_temporal.csv")
        if rq2_master is not None:
            print(f"  📄 master_rq2_cross_sectional.csv")
        if rq1_master is not None and rq2_master is not None:
            print(f"  📄 master_combined_all.csv")
        print()


if __name__ == "__main__":
    main()
