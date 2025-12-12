"""
collect_rq1_metrics.py
Collect historical GitHub metrics for RQ1 temporal analysis.

This script collects 5 key metrics for each version:
1. Stars (cumulative)
2. Contributors (cumulative)
3. Commits (cumulative)
4. Issues Created (cumulative)
5. PRs Merged (cumulative)

Output: rq1_temporal_metrics.csv with 9 rows (3 engines × 3 versions)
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
    ENGINES_RQ1,
    OUTPUT_DIR,
    GODOT_STAR_METHOD,
    get_repo_path,
    validate_config,
)

from utils import (
    check_rate_limit,
    wait_for_rate_limit,
    get_stars_rest_api,
    get_stars_graphql,
    get_contributors_count,
    get_commits_count,
    get_search_count,
    save_checkpoint,
    load_checkpoint,
    format_duration,
    estimate_remaining_time,
)


# ==============================================================================
# LOGGING SETUP
# ==============================================================================

def setup_logging(log_file: str = "rq1_errors.log") -> None:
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

def collect_stars(
    repo: str,
    target_date: str,
    dry_run: bool = False
) -> Optional[int]:
    """
    Collect cumulative star count at target date.

    Args:
        repo: Repository in "owner/repo" format
        target_date: ISO 8601 date string
        dry_run: If True, return mock data instead of making API calls

    Returns:
        Number of stars, or None if failed
    """
    if dry_run:
        print(f"      [DRY RUN] Would fetch stars for {repo}")
        return 1000

    # Special handling for Godot (100k+ stars)
    if repo == "godotengine/godot":
        if GODOT_STAR_METHOD == "graphql":
            print(f"      Using GraphQL for Godot stars (complete but slow)")
            return get_stars_graphql(repo, target_date)
        else:
            print(f"      Using REST API for Godot stars (limited to ~40k)")
            star_count, is_complete = get_stars_rest_api(repo, target_date)
            if not is_complete:
                print(f"      ⚠️  Star count truncated at {star_count} (repo has >40k stars)")
                print(f"      ℹ️  Set GODOT_STAR_METHOD='graphql' in config.py for complete count")
            return star_count
    else:
        # For other repos, REST API should be sufficient
        star_count, is_complete = get_stars_rest_api(repo, target_date)
        return star_count


def collect_contributors(
    repo_path: str,
    target_date: str,
    dry_run: bool = False
) -> Optional[int]:
    """
    Collect cumulative contributor count at target date using local git.

    Args:
        repo_path: Path to local repository
        target_date: ISO 8601 date string
        dry_run: If True, return mock data

    Returns:
        Number of contributors, or None if failed
    """
    if dry_run:
        print(f"      [DRY RUN] Would count contributors in {repo_path}")
        return 50

    return get_contributors_count(repo_path, before_date=target_date)


def collect_commits(
    repo_path: str,
    target_date: str,
    dry_run: bool = False
) -> Optional[int]:
    """
    Collect cumulative commit count at target date using local git.

    Args:
        repo_path: Path to local repository
        target_date: ISO 8601 date string
        dry_run: If True, return mock data

    Returns:
        Number of commits, or None if failed
    """
    if dry_run:
        print(f"      [DRY RUN] Would count commits in {repo_path}")
        return 5000

    return get_commits_count(repo_path, before_date=target_date)


def collect_issues_created(
    repo: str,
    target_date: str,
    dry_run: bool = False
) -> Optional[int]:
    """
    Collect cumulative issue count created by target date.

    Args:
        repo: Repository in "owner/repo" format
        target_date: ISO 8601 date string
        dry_run: If True, return mock data

    Returns:
        Number of issues created, or None if failed
    """
    if dry_run:
        print(f"      [DRY RUN] Would search issues for {repo}")
        return 200

    # Convert date format for search API (YYYY-MM-DD)
    search_date = target_date.split('T')[0]
    query = f"repo:{repo} is:issue created:<={search_date}"

    return get_search_count(query)


def collect_prs_merged(
    repo: str,
    target_date: str,
    dry_run: bool = False
) -> Optional[int]:
    """
    Collect cumulative PR count merged by target date.

    Args:
        repo: Repository in "owner/repo" format
        target_date: ISO 8601 date string
        dry_run: If True, return mock data

    Returns:
        Number of PRs merged, or None if failed
    """
    if dry_run:
        print(f"      [DRY RUN] Would search PRs for {repo}")
        return 150

    # Convert date format for search API (YYYY-MM-DD)
    search_date = target_date.split('T')[0]
    query = f"repo:{repo} is:pr merged:<={search_date}"

    return get_search_count(query)


def collect_version_metrics(
    repo: str,
    version: str,
    release_date: str,
    dry_run: bool = False,
    verbose: bool = True
) -> Dict[str, Any]:
    """
    Collect all metrics for a single version.

    Args:
        repo: Repository in "owner/repo" format
        version: Version tag (e.g., "v3.0")
        release_date: ISO 8601 date string
        dry_run: If True, return mock data
        verbose: If True, print detailed progress

    Returns:
        Dictionary with all metrics for this version
    """
    repo_path = get_repo_path(repo)

    if verbose:
        print(f"\n   📊 Collecting metrics for {repo} {version} ({release_date})")

    # Verify local repo exists
    if not dry_run and not os.path.exists(repo_path):
        logging.error(f"Repository not found: {repo_path}")
        print(f"      ❌ Repository not cloned: {repo_path}")
        return None

    metrics = {
        'engine': repo,
        'version': version,
        'release_date': release_date,
        'stars': None,
        'contributors': None,
        'commits': None,
        'issues_created': None,
        'prs_merged': None,
    }

    # Collect each metric with error handling
    try:
        # Stars (API call)
        print(f"      Collecting stars...")
        metrics['stars'] = collect_stars(repo, release_date, dry_run)

        # Contributors (local git)
        print(f"      Collecting contributors...")
        metrics['contributors'] = collect_contributors(repo_path, release_date, dry_run)

        # Commits (local git)
        print(f"      Collecting commits...")
        metrics['commits'] = collect_commits(repo_path, release_date, dry_run)

        # Issues created (API call)
        print(f"      Collecting issues created...")
        wait_for_rate_limit(min_remaining=50, api_type='search')
        metrics['issues_created'] = collect_issues_created(repo, release_date, dry_run)

        # PRs merged (API call)
        print(f"      Collecting PRs merged...")
        wait_for_rate_limit(min_remaining=50, api_type='search')
        metrics['prs_merged'] = collect_prs_merged(repo, release_date, dry_run)

        # Summary
        if verbose:
            print(f"      ✅ Completed: {metrics['stars']} stars, "
                  f"{metrics['contributors']} contributors, "
                  f"{metrics['commits']} commits, "
                  f"{metrics['issues_created']} issues, "
                  f"{metrics['prs_merged']} PRs")

    except Exception as e:
        logging.error(f"Error collecting metrics for {repo} {version}: {e}")
        print(f"      ❌ Error: {e}")

    return metrics


# ==============================================================================
# MAIN COLLECTION LOGIC
# ==============================================================================

def collect_all_metrics(
    resume: bool = True,
    dry_run: bool = False,
    verbose: bool = True
) -> List[Dict[str, Any]]:
    """
    Collect metrics for all engines and versions defined in config.

    Args:
        resume: If True, try to resume from checkpoint
        dry_run: If True, don't make real API calls
        verbose: If True, print detailed progress

    Returns:
        List of metric dictionaries
    """
    print(f"\n{'='*70}")
    print("RQ1: Temporal Analysis - Collecting Historical Metrics")
    print(f"{'='*70}")

    # Check rate limits before starting
    if not dry_run:
        check_rate_limit()

    # Try to resume from checkpoint
    checkpoint_file = os.path.join(OUTPUT_DIR, "rq1_temporal_metrics.csv")
    all_metrics = []

    if resume:
        loaded_data = load_checkpoint(checkpoint_file)
        if loaded_data:
            all_metrics = loaded_data
            print(f"\n✅ Resuming from checkpoint with {len(all_metrics)} existing records")

    # Determine which versions still need to be collected
    completed_versions = set()
    for metric in all_metrics:
        completed_versions.add((metric['engine'], metric['version']))

    # Count total work
    total_versions = sum(len(versions) for versions in ENGINES_RQ1.values())
    remaining_versions = total_versions - len(completed_versions)

    print(f"\n📈 Total versions to process: {total_versions}")
    print(f"   Already completed: {len(completed_versions)}")
    print(f"   Remaining: {remaining_versions}")

    if remaining_versions == 0:
        print("\n✅ All versions already collected!")
        return all_metrics

    # Start collecting
    start_time = time.time()
    versions_processed = len(completed_versions)

    for engine_idx, (repo, versions) in enumerate(ENGINES_RQ1.items(), 1):
        print(f"\n{'='*70}")
        print(f"Engine {engine_idx}/{len(ENGINES_RQ1)}: {repo}")
        print(f"{'='*70}")

        for version_idx, (version, release_date) in enumerate(versions, 1):
            # Skip if already completed
            if (repo, version) in completed_versions:
                print(f"\n   ⏭️  Skipping {version} (already completed)")
                continue

            # Collect metrics for this version
            metrics = collect_version_metrics(
                repo, version, release_date,
                dry_run=dry_run,
                verbose=verbose
            )

            if metrics:
                all_metrics.append(metrics)
                versions_processed += 1

                # Save checkpoint after each version
                save_checkpoint(all_metrics, checkpoint_file)

                # Show progress estimate
                elapsed = time.time() - start_time
                eta = estimate_remaining_time(
                    versions_processed - len(completed_versions),
                    remaining_versions,
                    elapsed
                )
                print(f"\n   Progress: {versions_processed}/{total_versions} versions "
                      f"({versions_processed/total_versions*100:.1f}%) - ETA: {eta}")

        # Check rate limit after each engine
        if not dry_run and engine_idx < len(ENGINES_RQ1):
            wait_for_rate_limit(min_remaining=100, api_type='search')

    # Final summary
    elapsed = time.time() - start_time
    print(f"\n{'='*70}")
    print(f"Collection Complete!")
    print(f"{'='*70}")
    print(f"Total versions processed: {versions_processed}")
    print(f"Total time: {format_duration(elapsed)}")
    print(f"Average time per version: {format_duration(elapsed / versions_processed)}")

    return all_metrics


def save_final_results(metrics: List[Dict[str, Any]], output_file: str) -> None:
    """
    Save final results to CSV file.

    Args:
        metrics: List of metric dictionaries
        output_file: Output CSV filename
    """
    try:
        df = pd.DataFrame(metrics)

        # Ensure columns are in the correct order
        columns = [
            'engine',
            'version',
            'release_date',
            'stars',
            'contributors',
            'commits',
            'issues_created',
            'prs_merged'
        ]
        df = df[columns]

        # Sort by engine and release date
        df['release_date_dt'] = pd.to_datetime(df['release_date'])
        df = df.sort_values(['engine', 'release_date_dt'])
        df = df.drop('release_date_dt', axis=1)

        # Save to CSV
        df.to_csv(output_file, index=False)

        print(f"\n💾 Final results saved to: {output_file}")
        print(f"\n📊 Summary statistics:")
        print(df.to_string(index=False))

        # Check for any missing data
        missing = df.isnull().sum()
        if missing.any():
            print(f"\n⚠️  Warning: Missing data detected:")
            print(missing[missing > 0])

    except Exception as e:
        logging.error(f"Error saving final results: {e}")
        print(f"\n❌ Error saving results: {e}")


# ==============================================================================
# COMMAND LINE INTERFACE
# ==============================================================================

def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="Collect historical GitHub metrics for RQ1 temporal analysis",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Normal run (with checkpoint resume)
  python collect_rq1_metrics.py

  # Fresh start (ignore checkpoints)
  python collect_rq1_metrics.py --no-resume

  # Dry run (test without API calls)
  python collect_rq1_metrics.py --dry-run

  # Quiet mode
  python collect_rq1_metrics.py --quiet
        """
    )

    parser.add_argument(
        '--no-resume',
        action='store_true',
        help='Start fresh, ignore existing checkpoint'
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
        help='Custom output filename (default: rq1_temporal_metrics.csv)'
    )

    args = parser.parse_args()

    # Setup
    setup_logging()

    print("\n" + "="*70)
    print("RQ1 Temporal Analysis - GitHub Metrics Collection")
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
        output_file = os.path.join(OUTPUT_DIR, "rq1_temporal_metrics.csv")

    # Ensure output directory exists
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    # Show what we're about to do
    print(f"\nConfiguration:")
    print(f"  Engines: {len(ENGINES_RQ1)}")
    print(f"  Total versions: {sum(len(v) for v in ENGINES_RQ1.values())}")
    print(f"  Output file: {output_file}")
    print(f"  Resume from checkpoint: {not args.no_resume}")
    print(f"  Dry run: {args.dry_run}")

    if args.dry_run:
        print(f"\n⚠️  DRY RUN MODE - No real API calls will be made")

    # Warn about Godot stars
    if "godotengine/godot" in ENGINES_RQ1:
        print(f"\nℹ️  Godot star collection method: {GODOT_STAR_METHOD}")
        if GODOT_STAR_METHOD == "rest_api":
            print(f"   Note: Will be limited to ~40k stars")
            print(f"   Set GODOT_STAR_METHOD='graphql' in config.py for complete count")
        else:
            print(f"   Note: GraphQL method will take 30-60 minutes for Godot")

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
            resume=(not args.no_resume),
            dry_run=args.dry_run,
            verbose=(not args.quiet)
        )

        # Save final results
        if metrics:
            save_final_results(metrics, output_file)
            print(f"\n✅ Success! Data collected for {len(metrics)} versions")
        else:
            print(f"\n⚠️  No data collected")
            sys.exit(1)

    except KeyboardInterrupt:
        print("\n\n⏸️  Interrupted by user")
        print("   Progress has been saved to checkpoint file")
        print("   Run again with same command to resume")
        sys.exit(0)

    except Exception as e:
        logging.error(f"Fatal error: {e}", exc_info=True)
        print(f"\n❌ Fatal error: {e}")
        print("   Check rq1_errors.log for details")
        sys.exit(1)


if __name__ == "__main__":
    main()
