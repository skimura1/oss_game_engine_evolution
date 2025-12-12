"""
collect_rq2_metrics.py
Collect current-state GitHub metrics for RQ2 cross-sectional analysis.

This script collects 9 metrics for each engine's current state:
1. Current stars
2. Current contributors
3. Current commits
4. Total issues created
5. Open issues
6. Closed issues
7. Total PRs merged
8. Open PRs
9. Forks

Output: rq2_cross_sectional_metrics.csv with 3 rows (one per engine)
Includes a collection_date timestamp (ISO 8601 format) for each row.
"""

import os
import sys
import time
import argparse
import logging
from datetime import datetime
from typing import Dict, Any, List, Optional
import pandas as pd

# Add project root to path for imports
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../..')))

from config import (
    ENGINES_RQ2,
    OUTPUT_DIR,
    get_repo_path,
    validate_config,
)

from utils import (
    check_rate_limit,
    wait_for_rate_limit,
    get_repo_info,
    get_contributors_count,
    get_commits_count,
    get_search_count,
    format_duration,
)


# ==============================================================================
# LOGGING SETUP
# ==============================================================================

def setup_logging(log_file: str = "rq2_errors.log") -> None:
    """Configure logging to file and console."""
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler(log_file),
            logging.StreamHandler()
        ]
    )


# ==============================================================================
# METRIC COLLECTION FUNCTIONS
# ==============================================================================

def collect_repo_api_metrics(repo: str, dry_run: bool = False) -> Dict[str, int]:
    """
    Collect metrics from repository API endpoint.

    This gives us: stars, forks, open_issues

    Args:
        repo: Repository in "owner/repo" format
        dry_run: If True, return mock data

    Returns:
        Dictionary with API metrics
    """
    if dry_run:
        print(f"      [DRY RUN] Would fetch repo info from API")
        return {
            'stars': 10000,
            'forks': 2000,
            'open_issues': 500,
        }

    repo_data = get_repo_info(repo)

    if not repo_data:
        logging.error(f"Failed to get repo info for {repo}")
        return {
            'stars': None,
            'forks': None,
            'open_issues': None,
        }

    return {
        'stars': repo_data.get('stargazers_count'),
        'forks': repo_data.get('forks_count'),
        'open_issues': repo_data.get('open_issues_count'),  # This includes PRs
    }


def collect_git_metrics(repo_path: str, dry_run: bool = False) -> Dict[str, int]:
    """
    Collect metrics from local git repository.

    This gives us: contributors, commits

    Args:
        repo_path: Path to local repository
        dry_run: If True, return mock data

    Returns:
        Dictionary with git metrics
    """
    if dry_run:
        print(f"      [DRY RUN] Would count git metrics in {repo_path}")
        return {
            'contributors': 500,
            'commits': 15000,
        }

    # Verify repo exists
    if not os.path.exists(repo_path):
        logging.error(f"Repository not found: {repo_path}")
        return {
            'contributors': None,
            'commits': None,
        }

    return {
        'contributors': get_contributors_count(repo_path, before_date=None),
        'commits': get_commits_count(repo_path, before_date=None),
    }


def collect_issue_metrics(repo: str, dry_run: bool = False) -> Dict[str, int]:
    """
    Collect issue-related metrics using search API.

    This gives us: total_issues, closed_issues
    (open_issues comes from repo API, but we can verify it)

    Args:
        repo: Repository in "owner/repo" format
        dry_run: If True, return mock data

    Returns:
        Dictionary with issue metrics
    """
    if dry_run:
        print(f"      [DRY RUN] Would search issues")
        return {
            'total_issues': 8000,
            'closed_issues': 7000,
        }

    wait_for_rate_limit(min_remaining=50, api_type='search')

    # Total issues (all time)
    total_query = f"repo:{repo} is:issue"
    total_issues = get_search_count(total_query)

    # Closed issues
    closed_query = f"repo:{repo} is:issue is:closed"
    closed_issues = get_search_count(closed_query)

    return {
        'total_issues': total_issues,
        'closed_issues': closed_issues,
    }


def collect_pr_metrics(repo: str, dry_run: bool = False) -> Dict[str, int]:
    """
    Collect pull request metrics using search API.

    This gives us: total_prs_merged, open_prs

    Args:
        repo: Repository in "owner/repo" format
        dry_run: If True, return mock data

    Returns:
        Dictionary with PR metrics
    """
    if dry_run:
        print(f"      [DRY RUN] Would search PRs")
        return {
            'total_prs': 5000,
            'open_prs': 150,
        }

    wait_for_rate_limit(min_remaining=50, api_type='search')

    # Total PRs merged
    merged_query = f"repo:{repo} is:pr is:merged"
    total_prs = get_search_count(merged_query)

    # Open PRs
    open_query = f"repo:{repo} is:pr is:open"
    open_prs = get_search_count(open_query)

    return {
        'total_prs': total_prs,
        'open_prs': open_prs,
    }


def collect_engine_metrics(
    repo: str,
    dry_run: bool = False,
    verbose: bool = True
) -> Dict[str, Any]:
    """
    Collect all current-state metrics for a single engine.

    Args:
        repo: Repository in "owner/repo" format
        dry_run: If True, return mock data
        verbose: If True, print detailed progress

    Returns:
        Dictionary with all metrics for this engine
    """
    repo_path = get_repo_path(repo)

    if verbose:
        print(f"\n   📊 Collecting metrics for {repo}")

    # Get current timestamp in ISO 8601 format
    collection_timestamp = datetime.now().isoformat()

    metrics = {
        'engine': repo,
        'collection_date': collection_timestamp,
        'stars': None,
        'contributors': None,
        'commits': None,
        'total_issues': None,
        'open_issues': None,
        'closed_issues': None,
        'total_prs': None,
        'open_prs': None,
        'forks': None,
    }

    try:
        # Collect from repo API (stars, forks, open_issues)
        print(f"      Collecting from GitHub API...")
        api_metrics = collect_repo_api_metrics(repo, dry_run)
        metrics['stars'] = api_metrics['stars']
        metrics['forks'] = api_metrics['forks']
        metrics['open_issues'] = api_metrics['open_issues']

        # Collect from local git (contributors, commits)
        print(f"      Collecting from local git repository...")
        git_metrics = collect_git_metrics(repo_path, dry_run)
        metrics['contributors'] = git_metrics['contributors']
        metrics['commits'] = git_metrics['commits']

        # Collect issue metrics (total, closed)
        print(f"      Collecting issue metrics...")
        issue_metrics = collect_issue_metrics(repo, dry_run)
        metrics['total_issues'] = issue_metrics['total_issues']
        metrics['closed_issues'] = issue_metrics['closed_issues']

        # Collect PR metrics (merged, open)
        print(f"      Collecting PR metrics...")
        pr_metrics = collect_pr_metrics(repo, dry_run)
        metrics['total_prs'] = pr_metrics['total_prs']
        metrics['open_prs'] = pr_metrics['open_prs']

        # Summary
        if verbose:
            print(f"      ✅ Completed: {metrics['stars']:,} stars, "
                  f"{metrics['contributors']:,} contributors, "
                  f"{metrics['commits']:,} commits")
            print(f"         Issues: {metrics['total_issues']:,} total "
                  f"({metrics['open_issues']:,} open, {metrics['closed_issues']:,} closed)")
            print(f"         PRs: {metrics['total_prs']:,} merged, "
                  f"{metrics['open_prs']:,} open")
            print(f"         Forks: {metrics['forks']:,}")

    except Exception as e:
        logging.error(f"Error collecting metrics for {repo}: {e}")
        print(f"      ❌ Error: {e}")

    return metrics


# ==============================================================================
# MAIN COLLECTION LOGIC
# ==============================================================================

def collect_all_metrics(
    dry_run: bool = False,
    verbose: bool = True
) -> List[Dict[str, Any]]:
    """
    Collect current-state metrics for all engines defined in config.

    Args:
        dry_run: If True, don't make real API calls
        verbose: If True, print detailed progress

    Returns:
        List of metric dictionaries
    """
    print(f"\n{'='*70}")
    print("RQ2: Cross-Sectional Analysis - Collecting Current Metrics")
    print(f"{'='*70}")

    # Check rate limits before starting
    if not dry_run:
        check_rate_limit()

    print(f"\n📈 Total engines to process: {len(ENGINES_RQ2)}")

    all_metrics = []
    start_time = time.time()

    for engine_idx, repo in enumerate(ENGINES_RQ2, 1):
        print(f"\n{'='*70}")
        print(f"Engine {engine_idx}/{len(ENGINES_RQ2)}: {repo}")
        print(f"{'='*70}")

        # Collect metrics for this engine
        metrics = collect_engine_metrics(
            repo,
            dry_run=dry_run,
            verbose=verbose
        )

        if metrics:
            all_metrics.append(metrics)

        # Show progress
        print(f"\n   Progress: {engine_idx}/{len(ENGINES_RQ2)} engines "
              f"({engine_idx/len(ENGINES_RQ2)*100:.1f}%)")

        # Check rate limit between engines
        if not dry_run and engine_idx < len(ENGINES_RQ2):
            wait_for_rate_limit(min_remaining=100, api_type='search')

    # Final summary
    elapsed = time.time() - start_time
    print(f"\n{'='*70}")
    print(f"Collection Complete!")
    print(f"{'='*70}")
    print(f"Total engines processed: {len(all_metrics)}")
    print(f"Total time: {format_duration(elapsed)}")
    print(f"Average time per engine: {format_duration(elapsed / len(all_metrics))}")

    return all_metrics


def save_results(metrics: List[Dict[str, Any]], output_file: str) -> None:
    """
    Save results to CSV file.

    Args:
        metrics: List of metric dictionaries
        output_file: Output CSV filename
    """
    try:
        df = pd.DataFrame(metrics)

        # Ensure columns are in the correct order
        columns = [
            'engine',
            'collection_date',
            'stars',
            'contributors',
            'commits',
            'total_issues',
            'open_issues',
            'closed_issues',
            'total_prs',
            'open_prs',
            'forks',
        ]
        df = df[columns]

        # Sort by engine name
        df = df.sort_values('engine')

        # Add a note about collection date
        collection_dates = df['collection_date'].unique()
        if len(collection_dates) == 1:
            print(f"\n📅 Collection date: {collection_dates[0]}")

        # Save to CSV
        df.to_csv(output_file, index=False)

        print(f"\n💾 Results saved to: {output_file}")
        print(f"\n📊 Summary statistics:")
        print(df.to_string(index=False))

        # Check for any missing data
        missing = df.isnull().sum()
        if missing.any():
            print(f"\n⚠️  Warning: Missing data detected:")
            print(missing[missing > 0])

        # Additional insights
        print(f"\n📈 Quick insights:")
        print(f"   Total stars across all engines: {df['stars'].sum():,}")
        print(f"   Total contributors across all engines: {df['contributors'].sum():,}")
        print(f"   Total commits across all engines: {df['commits'].sum():,}")
        print(f"   Most starred: {df.loc[df['stars'].idxmax(), 'engine']} "
              f"({df['stars'].max():,} stars)")
        print(f"   Most active (commits): {df.loc[df['commits'].idxmax(), 'engine']} "
              f"({df['commits'].max():,} commits)")

    except Exception as e:
        logging.error(f"Error saving results: {e}")
        print(f"\n❌ Error saving results: {e}")


# ==============================================================================
# COMMAND LINE INTERFACE
# ==============================================================================

def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="Collect current-state GitHub metrics for RQ2 cross-sectional analysis",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Normal run
  python collect_rq2_metrics.py

  # Dry run (test without API calls)
  python collect_rq2_metrics.py --dry-run

  # Quiet mode
  python collect_rq2_metrics.py --quiet

  # Custom output file
  python collect_rq2_metrics.py --output my_results.csv
        """
    )

    parser.add_argument(
        '--dry-run',
        action='store_true',
        help='Test run without making API calls (uses mock data)'
    )

    parser.add_argument(
        '--quiet',
        action='store_true',
        help='Reduce output verbosity'
    )

    parser.add_argument(
        '--output',
        type=str,
        default=None,
        help='Custom output filename (default: rq2_cross_sectional_metrics.csv)'
    )

    args = parser.parse_args()

    # Setup
    setup_logging()

    print("\n" + "="*70)
    print("RQ2 Cross-Sectional Analysis - GitHub Metrics Collection")
    print("="*70)

    # Validate configuration
    if not args.dry_run:
        print("\nValidating configuration...")
        if not validate_config():
            print("\n❌ Configuration validation failed!")
            print("   Please fix the issues above and try again.")
            sys.exit(1)

    # Determine output file
    output_file = args.output
    if not output_file:
        output_file = os.path.join(OUTPUT_DIR, "rq2_cross_sectional_metrics.csv")

    # Ensure output directory exists
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    # Show what we're about to do
    print(f"\nConfiguration:")
    print(f"  Engines: {len(ENGINES_RQ2)}")
    for repo in ENGINES_RQ2:
        print(f"    - {repo}")
    print(f"  Output file: {output_file}")
    print(f"  Dry run: {args.dry_run}")

    if args.dry_run:
        print(f"\n⚠️  DRY RUN MODE - No real API calls will be made")

    # Estimate time
    print(f"\nℹ️  Estimated time: 2-5 minutes")

    # Confirm to proceed (unless dry run)
    if not args.dry_run:
        print("\nPress Ctrl+C to cancel, or Enter to continue...")
        try:
            input()
        except KeyboardInterrupt:
            print("\n\n❌ Cancelled by user")
            sys.exit(0)

    # Collect metrics
    try:
        metrics = collect_all_metrics(
            dry_run=args.dry_run,
            verbose=(not args.quiet)
        )

        # Save results
        if metrics:
            save_results(metrics, output_file)
            print(f"\n✅ Success! Data collected for {len(metrics)} engines")
        else:
            print(f"\n⚠️  No data collected")
            sys.exit(1)

    except KeyboardInterrupt:
        print("\n\n❌ Interrupted by user")
        sys.exit(0)

    except Exception as e:
        logging.error(f"Fatal error: {e}", exc_info=True)
        print(f"\n❌ Fatal error: {e}")
        print("   Check rq2_errors.log for details")
        sys.exit(1)


if __name__ == "__main__":
    main()
