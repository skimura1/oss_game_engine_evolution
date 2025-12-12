#!/usr/bin/env python
"""
SIG Complexity Analysis for RQ1 Temporal Data

This script automates SIG complexity analysis across multiple versions of game engines
for temporal analysis (RQ1). It:

1. Reads version information from rq1_temporal_metrics.csv
2. For each engine/version:
   - Checks out the specific version tag
   - Runs lizard-based SIG complexity analysis
   - Collects function-level and summary metrics
3. Outputs a consolidated CSV with temporal SIG metrics

Usage:
    python sig_rq1_temporal.py [options]

Examples:
    # Analyze all engines and versions
    python sig_rq1_temporal.py

    # Analyze specific engine only
    python sig_rq1_temporal.py --engine godotengine/godot

    # Dry run (no git checkout, no analysis)
    python sig_rq1_temporal.py --dry-run

    # Resume from checkpoint
    python sig_rq1_temporal.py --resume

    # Custom output directory
    python sig_rq1_temporal.py --out-dir ./sig_analysis_results
"""

import argparse
import csv
import json
import os
import sys
import subprocess
import time
import logging
from dataclasses import dataclass, asdict
from typing import Dict, List, Optional, Set
from pathlib import Path

import pandas as pd

# Add project root to path for imports
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../..')))
import lizard

from config import REPOS_DIR, OUTPUT_DIR, get_repo_path


# ==============================================================================
# LOGGING SETUP
# ==============================================================================

def setup_logging(log_file: str = "sig_rq1_errors.log") -> None:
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
# DATA STRUCTURES
# ==============================================================================

@dataclass
class FunctionRecord:
    """Record for a single function's complexity metrics."""
    engine: str
    version: str
    file: str
    function: str
    long_name: str
    start_line: int
    nloc: int
    ccn: int
    token_count: int
    parameter_count: int
    risk_category: str


@dataclass
class ComplexityProfile:
    """SIG-style complexity profile for a codebase."""
    total_loc: int
    loc_low: int
    loc_moderate: int
    loc_high: int
    loc_very_high: int

    @property
    def pct_low(self) -> float:
        return self._pct(self.loc_low)

    @property
    def pct_moderate(self) -> float:
        return self._pct(self.loc_moderate)

    @property
    def pct_high(self) -> float:
        return self._pct(self.loc_high)

    @property
    def pct_very_high(self) -> float:
        return self._pct(self.loc_very_high)

    def _pct(self, value: int) -> float:
        if self.total_loc == 0:
            return 0.0
        return 100.0 * value / self.total_loc


@dataclass
class VersionInfo:
    """Information about a specific version to analyze."""
    engine: str
    version: str
    release_date: str


# ==============================================================================
# GIT OPERATIONS
# ==============================================================================

# Tag format mappings for repositories with non-standard version tags
TAG_FORMAT_MAP = {
    "godotengine/godot": {
        "v1.0": "1.0-stable",
        "v3.0": "3.0-stable",
        "v4.0": "4.0-stable",
    },
    "cocos2d/cocos2d-x": {
        "v3.0": "cocos2d-x-3.0",
        "v3.17": "cocos2d-x-3.17",
        "v4.0": "cocos2d-x-4.0",
    },
    # Pygame uses versions without 'v' prefix (handled automatically)
}


def get_actual_tag(engine: str, version_tag: str, repo_path: str) -> str:
    """
    Get the actual git tag to use for a given engine and version.

    Handles repository-specific tag formats by checking:
    1. Explicit mapping in TAG_FORMAT_MAP
    2. Common tag variants (with/without 'v' prefix)

    Args:
        engine: Engine name (e.g., "godotengine/godot")
        version_tag: Version from CSV (e.g., "v3.0")
        repo_path: Path to repository

    Returns:
        The actual tag to checkout
    """
    # Check explicit mapping first
    if engine in TAG_FORMAT_MAP and version_tag in TAG_FORMAT_MAP[engine]:
        return TAG_FORMAT_MAP[engine][version_tag]

    # Generate common variants
    variants = [version_tag]
    if version_tag.startswith('v'):
        variants.append(version_tag[1:])  # Try without 'v'
    else:
        variants.append(f'v{version_tag}')  # Try with 'v'

    # Try to find which variant exists
    for tag in variants:
        try:
            result = subprocess.run(
                ["git", "tag", "-l", tag],
                cwd=repo_path,
                check=True,
                capture_output=True,
                text=True
            )
            if result.stdout.strip() == tag:
                return tag
        except subprocess.CalledProcessError:
            continue

    # If nothing found, return original
    return version_tag


def checkout_version(repo_path: str, version_tag: str, engine: str = None, dry_run: bool = False) -> bool:
    """
    Checkout a specific version tag in the repository.

    Handles different tag formats per repository using TAG_FORMAT_MAP.

    Args:
        repo_path: Path to the git repository
        version_tag: Git tag to checkout (e.g., "v3.0")
        engine: Engine name for tag format lookup (e.g., "godotengine/godot")
        dry_run: If True, don't actually checkout

    Returns:
        True if successful, False otherwise
    """
    if dry_run:
        print(f"      [DRY RUN] Would checkout {version_tag} in {repo_path}")
        return True

    try:
        # Fetch all tags to ensure we have the version
        subprocess.run(
            ["git", "fetch", "--tags"],
            cwd=repo_path,
            check=True,
            capture_output=True,
            text=True
        )

        # Get the actual tag to use
        if engine:
            actual_tag = get_actual_tag(engine, version_tag, repo_path)
        else:
            actual_tag = version_tag

        # Checkout the tag
        result = subprocess.run(
            ["git", "checkout", actual_tag],
            cwd=repo_path,
            check=True,
            capture_output=True,
            text=True
        )

        logging.info(f"Checked out {actual_tag} in {repo_path}")
        if actual_tag != version_tag:
            print(f"      ✅ Checked out tag: {actual_tag} (mapped from {version_tag})")
        else:
            print(f"      ✅ Checked out tag: {actual_tag}")
        return True

    except subprocess.CalledProcessError as e:
        logging.error(f"Failed to checkout {version_tag} in {repo_path}: {e.stderr}")
        print(f"      ❌ Git checkout failed for {version_tag}")
        print(f"         Error: {e.stderr.strip()}")
        return False

    except Exception as e:
        logging.error(f"Unexpected error checking out {version_tag} in {repo_path}: {e}")
        print(f"      ❌ Unexpected error: {e}")
        return False


def get_current_commit_hash(repo_path: str) -> Optional[str]:
    """Get the current commit hash of the repository."""
    try:
        result = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=repo_path,
            check=True,
            capture_output=True,
            text=True
        )
        return result.stdout.strip()
    except subprocess.CalledProcessError as e:
        logging.error(f"Failed to get commit hash in {repo_path}: {e.stderr}")
        return None


# ==============================================================================
# FILE EXTENSIONS BY ENGINE
# ==============================================================================

ENGINE_FILE_EXTENSIONS = {
    "godotengine/godot": [".cpp", ".h", ".c"],
    "pygame/pygame": [".py", ".c", ".h"],
    "cocos2d/cocos2d-x": [".cpp", ".h", ".c", ".cc"],
    "bevyengine/bevy": [".rs"],
    "libgdx/libgdx": [".java", ".c", ".cpp", ".h"],
}

COMMON_EXCLUDE_DIRS = [
    ".git", ".svn", ".hg",
    "node_modules", "vendor", "third_party", "thirdparty", "external",
    "build", "bin", "obj", "dist", "target",
    "test", "tests", "Testing", "__pycache__", ".pytest_cache",
    ".venv", "venv", "env",
    "docs", "doc", "documentation",
]


# ==============================================================================
# COMPLEXITY ANALYSIS (from sig_complexity_rating.py)
# ==============================================================================

def classify_risk_category(ccn: int) -> str:
    """
    SIG complexity risk categories:
      1–10:  Low
      11–20: Moderate
      21–50: High
      >50:   Very High
    """
    if ccn <= 10:
        return "Low"
    elif ccn <= 20:
        return "Moderate"
    elif ccn <= 50:
        return "High"
    else:
        return "Very High"


def iter_source_files(
    paths: List[str],
    allowed_exts: Optional[Set[str]] = None,
    exclude_dirs: Optional[Set[str]] = None,
    max_file_size_kb: Optional[int] = 2048,
) -> List[str]:
    """Yield source file paths under the given paths."""
    if allowed_exts:
        allowed_exts = {ext.lower() for ext in allowed_exts}
    else:
        allowed_exts = set()

    exclude_dirs = set(exclude_dirs or [])
    max_bytes = max_file_size_kb * 1024 if max_file_size_kb is not None else None

    files = []
    for root_path in paths:
        if os.path.isfile(root_path):
            if _file_ok(root_path, allowed_exts, max_bytes):
                files.append(root_path)
            continue

        for dirpath, dirnames, filenames in os.walk(root_path):
            # Filter out excluded dirs
            dirnames[:] = [d for d in dirnames if d not in exclude_dirs]

            for fname in filenames:
                fpath = os.path.join(dirpath, fname)
                if _file_ok(fpath, allowed_exts, max_bytes):
                    files.append(fpath)

    return files


def _file_ok(path: str, allowed_exts: Set[str], max_bytes: Optional[int]) -> bool:
    if allowed_exts:
        _, ext = os.path.splitext(path)
        if ext.lower() not in allowed_exts:
            return False

    if max_bytes is not None:
        try:
            size = os.path.getsize(path)
        except OSError:
            return False
        if size > max_bytes:
            return False

    return True


def analyze_file_with_lizard(path: str, engine: str, version: str) -> List[FunctionRecord]:
    """Run lizard on a single file and return FunctionRecord objects."""
    records: List[FunctionRecord] = []
    try:
        info = lizard.analyze_file(path)
    except Exception as e:
        # If lizard can't parse a file, skip it
        logging.debug(f"Failed to analyze {path}: {e}")
        return records

    for func in info.function_list:
        ccn = getattr(func, "cyclomatic_complexity", None)
        nloc = getattr(func, "nloc", None)
        if ccn is None or nloc is None:
            continue

        risk = classify_risk_category(ccn)

        record = FunctionRecord(
            engine=engine,
            version=version,
            file=os.path.abspath(info.filename),
            function=func.name,
            long_name=getattr(func, "long_name", func.name),
            start_line=getattr(func, "start_line", -1),
            nloc=nloc,
            ccn=ccn,
            token_count=getattr(func, "token_count", -1),
            parameter_count=getattr(func, "parameter_count", -1),
            risk_category=risk,
        )
        records.append(record)

    return records


def build_complexity_profile(functions: List[FunctionRecord]) -> ComplexityProfile:
    """Build a complexity profile from function records."""
    loc_low = loc_mod = loc_high = loc_vhigh = 0

    for f in functions:
        if f.risk_category == "Low":
            loc_low += f.nloc
        elif f.risk_category == "Moderate":
            loc_mod += f.nloc
        elif f.risk_category == "High":
            loc_high += f.nloc
        elif f.risk_category == "Very High":
            loc_vhigh += f.nloc

    total = loc_low + loc_mod + loc_high + loc_vhigh
    return ComplexityProfile(
        total_loc=total,
        loc_low=loc_low,
        loc_moderate=loc_mod,
        loc_high=loc_high,
        loc_very_high=loc_vhigh,
    )


def compute_sig_stars_from_profile(profile: ComplexityProfile) -> float:
    """
    Compute SIG-like star rating from complexity profile.

    Note: This is a heuristic example. Adjust thresholds as needed.
    """
    if profile.total_loc == 0:
        return 3.0

    p_low = profile.pct_low
    p_mod = profile.pct_moderate
    p_high = profile.pct_high
    p_vhigh = profile.pct_very_high

    # 5★: at least 80% in Low, <= 5% in Very High
    if p_low >= 80.0 and p_vhigh <= 5.0:
        return 5.0

    # 4★: at least 65% in Low, <= 10% in Very High, and High+VeryHigh <= 25%
    if p_low >= 65.0 and p_vhigh <= 10.0 and (p_high + p_vhigh) <= 25.0:
        return 4.0

    # 3★: somewhat balanced, but not great
    if p_vhigh <= 20.0 and (p_high + p_vhigh) <= 40.0:
        return 3.0

    # 2★: lots of complex code
    if p_vhigh <= 35.0:
        return 2.0

    # 1★: very large share in Very High
    return 1.0


# ==============================================================================
# VERSION ANALYSIS
# ==============================================================================

def analyze_version(
    version_info: VersionInfo,
    out_dir: str,
    dry_run: bool = False,
    verbose: bool = True
) -> Optional[Dict]:
    """
    Analyze a single version of an engine.

    Args:
        version_info: Version information
        out_dir: Output directory for results
        dry_run: If True, don't actually analyze
        verbose: If True, print detailed progress

    Returns:
        Dictionary with summary metrics, or None if failed
    """
    repo_path = get_repo_path(version_info.engine)

    if verbose:
        print(f"\n   📊 Analyzing {version_info.engine} {version_info.version}")

    # Verify repo exists
    if not os.path.exists(repo_path):
        logging.error(f"Repository not found: {repo_path}")
        print(f"      ❌ Repository not found: {repo_path}")
        return None

    # Checkout the version
    if not checkout_version(repo_path, version_info.version, version_info.engine, dry_run):
        print(f"      ❌ Failed to checkout {version_info.version}")
        return None

    # Get commit hash for verification
    commit_hash = get_current_commit_hash(repo_path) if not dry_run else "dry-run"

    if dry_run:
        print(f"      [DRY RUN] Would analyze files in {repo_path}")
        # Return mock data for dry run
        return {
            'engine': version_info.engine,
            'version': version_info.version,
            'release_date': version_info.release_date,
            'commit_hash': commit_hash,
            'total_loc': 10000,
            'loc_low': 6000,
            'loc_moderate': 2000,
            'loc_high': 1500,
            'loc_very_high': 500,
            'pct_low': 60.0,
            'pct_moderate': 20.0,
            'pct_high': 15.0,
            'pct_very_high': 5.0,
            'sig_stars': 3.0,
            'num_functions': 1000,
            'num_files': 500,
        }

    # Get file extensions for this engine
    allowed_exts = set(ENGINE_FILE_EXTENSIONS.get(version_info.engine, [".c", ".cpp", ".h", ".py"]))

    # Collect source files
    print(f"      Collecting source files...")
    files = iter_source_files(
        [repo_path],
        allowed_exts=allowed_exts,
        exclude_dirs=set(COMMON_EXCLUDE_DIRS),
        max_file_size_kb=2048
    )

    if not files:
        print(f"      ⚠️  No source files found!")
        logging.warning(f"No source files found for {version_info.engine} {version_info.version}")
        return None

    print(f"      Found {len(files)} source files")

    # Analyze all files
    print(f"      Analyzing with lizard...")
    all_functions: List[FunctionRecord] = []

    start_time = time.time()
    for idx, fpath in enumerate(files, start=1):
        recs = analyze_file_with_lizard(fpath, version_info.engine, version_info.version)
        all_functions.extend(recs)

        if verbose and idx % 100 == 0:
            elapsed = time.time() - start_time
            rate = idx / elapsed
            eta = (len(files) - idx) / rate
            print(f"      Progress: {idx}/{len(files)} files ({idx/len(files)*100:.1f}%) - "
                  f"ETA: {eta:.0f}s - {len(all_functions)} functions")

    elapsed = time.time() - start_time
    print(f"      ✅ Analysis complete in {elapsed:.1f}s - {len(all_functions)} functions found")

    # Build complexity profile
    profile = build_complexity_profile(all_functions)
    stars = compute_sig_stars_from_profile(profile)

    # Save function-level details
    version_slug = version_info.version.replace("/", "_").replace(".", "_")
    engine_slug = version_info.engine.replace("/", "_")

    functions_csv = os.path.join(out_dir, f"{engine_slug}_{version_slug}_functions.csv")
    with open(functions_csv, "w", newline="", encoding="utf-8") as f:
        if all_functions:
            fieldnames = list(asdict(all_functions[0]).keys())
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            for rec in all_functions:
                writer.writerow(asdict(rec))

    if verbose:
        print(f"      📝 Function details saved to: {functions_csv}")
        print(f"      Complexity Profile:")
        print(f"         Total LOC:    {profile.total_loc:,}")
        print(f"         Low:          {profile.loc_low:,} ({profile.pct_low:.1f}%)")
        print(f"         Moderate:     {profile.loc_moderate:,} ({profile.pct_moderate:.1f}%)")
        print(f"         High:         {profile.loc_high:,} ({profile.pct_high:.1f}%)")
        print(f"         Very High:    {profile.loc_very_high:,} ({profile.pct_very_high:.1f}%)")
        print(f"         SIG Stars:    {stars:.1f}")

    # Return summary
    return {
        'engine': version_info.engine,
        'version': version_info.version,
        'release_date': version_info.release_date,
        'commit_hash': commit_hash,
        'total_loc': profile.total_loc,
        'loc_low': profile.loc_low,
        'loc_moderate': profile.loc_moderate,
        'loc_high': profile.loc_high,
        'loc_very_high': profile.loc_very_high,
        'pct_low': profile.pct_low,
        'pct_moderate': profile.pct_moderate,
        'pct_high': profile.pct_high,
        'pct_very_high': profile.pct_very_high,
        'sig_stars': stars,
        'num_functions': len(all_functions),
        'num_files': len(files),
    }


# ==============================================================================
# MAIN ANALYSIS WORKFLOW
# ==============================================================================

def load_rq1_versions(csv_path: str, engine_filter: Optional[str] = None) -> List[VersionInfo]:
    """
    Load version information from RQ1 CSV.

    Args:
        csv_path: Path to rq1_temporal_metrics.csv
        engine_filter: If provided, only return versions for this engine

    Returns:
        List of VersionInfo objects
    """
    try:
        df = pd.read_csv(csv_path)

        versions = []
        for _, row in df.iterrows():
            if engine_filter and row['engine'] != engine_filter:
                continue

            versions.append(VersionInfo(
                engine=row['engine'],
                version=row['version'],
                release_date=row['release_date']
            ))

        return versions

    except Exception as e:
        logging.error(f"Failed to load RQ1 versions from {csv_path}: {e}")
        print(f"❌ Failed to load RQ1 data: {e}")
        return []


def load_checkpoint(checkpoint_file: str) -> List[Dict]:
    """Load progress from checkpoint file."""
    if not os.path.exists(checkpoint_file):
        return []

    try:
        df = pd.read_csv(checkpoint_file)
        return df.to_dict('records')
    except Exception as e:
        logging.warning(f"Failed to load checkpoint: {e}")
        return []


def save_checkpoint(results: List[Dict], checkpoint_file: str) -> None:
    """Save progress to checkpoint file."""
    try:
        df = pd.DataFrame(results)
        df.to_csv(checkpoint_file, index=False)
        logging.info(f"Checkpoint saved to {checkpoint_file}")
    except Exception as e:
        logging.error(f"Failed to save checkpoint: {e}")


def run_analysis(
    rq1_csv: str,
    out_dir: str,
    engine_filter: Optional[str] = None,
    resume: bool = True,
    dry_run: bool = False,
    verbose: bool = True
) -> List[Dict]:
    """
    Run SIG complexity analysis for all RQ1 versions.

    Args:
        rq1_csv: Path to rq1_temporal_metrics.csv
        out_dir: Output directory
        engine_filter: If provided, only analyze this engine
        resume: If True, try to resume from checkpoint
        dry_run: If True, don't actually analyze
        verbose: If True, print detailed progress

    Returns:
        List of result dictionaries
    """
    print(f"\n{'='*70}")
    print("SIG Complexity Analysis for RQ1 Temporal Data")
    print(f"{'='*70}")

    # Create output directory
    os.makedirs(out_dir, exist_ok=True)

    # Load versions to analyze
    versions = load_rq1_versions(rq1_csv, engine_filter)
    if not versions:
        print("❌ No versions to analyze!")
        return []

    print(f"\n📊 Found {len(versions)} versions to analyze")

    # Load checkpoint if resuming
    checkpoint_file = os.path.join(out_dir, "sig_rq1_checkpoint.csv")
    results = []
    completed = set()

    if resume:
        results = load_checkpoint(checkpoint_file)
        for result in results:
            completed.add((result['engine'], result['version']))
        if completed:
            print(f"✅ Resuming from checkpoint with {len(completed)} completed versions")

    remaining = [v for v in versions if (v.engine, v.version) not in completed]
    print(f"📈 Remaining versions to analyze: {len(remaining)}/{len(versions)}")

    if not remaining:
        print("✅ All versions already analyzed!")
        return results

    # Analyze each version
    start_time = time.time()

    for idx, version_info in enumerate(remaining, 1):
        print(f"\n{'='*70}")
        print(f"Version {len(completed) + idx}/{len(versions)}: "
              f"{version_info.engine} {version_info.version}")
        print(f"{'='*70}")

        result = analyze_version(version_info, out_dir, dry_run, verbose)

        if result:
            results.append(result)

            # Save checkpoint after each version
            save_checkpoint(results, checkpoint_file)

            # Show ETA
            elapsed = time.time() - start_time
            rate = idx / elapsed
            eta = (len(remaining) - idx) / rate
            print(f"\n   Progress: {len(completed) + idx}/{len(versions)} "
                  f"({(len(completed) + idx)/len(versions)*100:.1f}%) - "
                  f"ETA: {eta/60:.1f}m")
        else:
            print(f"   ⚠️  Failed to analyze {version_info.engine} {version_info.version}")

    # Final summary
    elapsed = time.time() - start_time
    print(f"\n{'='*70}")
    print("Analysis Complete!")
    print(f"{'='*70}")
    print(f"Total versions analyzed: {len(results)}")
    print(f"Total time: {elapsed/60:.1f} minutes")
    print(f"Average time per version: {elapsed/len(remaining):.1f} seconds")

    return results


def save_final_results(results: List[Dict], output_file: str) -> None:
    """Save final consolidated results."""
    try:
        df = pd.DataFrame(results)

        # Sort by engine and release date
        df['release_date_dt'] = pd.to_datetime(df['release_date'])
        df = df.sort_values(['engine', 'release_date_dt'])
        df = df.drop('release_date_dt', axis=1)

        # Save to CSV
        df.to_csv(output_file, index=False)

        print(f"\n💾 Final results saved to: {output_file}")
        print(f"\n📊 Summary statistics:")
        print(df[['engine', 'version', 'total_loc', 'pct_low', 'pct_very_high', 'sig_stars']].to_string(index=False))

    except Exception as e:
        logging.error(f"Error saving final results: {e}")
        print(f"\n❌ Error saving results: {e}")


# ==============================================================================
# CLI
# ==============================================================================

def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="SIG Complexity Analysis for RQ1 Temporal Data",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Analyze all engines and versions
  python sig_rq1_temporal.py

  # Analyze specific engine only
  python sig_rq1_temporal.py --engine godotengine/godot

  # Dry run (test without actual analysis)
  python sig_rq1_temporal.py --dry-run

  # Resume from checkpoint
  python sig_rq1_temporal.py --resume

  # Custom output directory
  python sig_rq1_temporal.py --out-dir ./my_sig_results
        """
    )

    parser.add_argument(
        '--rq1-csv',
        type=str,
        default=None,
        help='Path to rq1_temporal_metrics.csv (default: outputs/rq1_temporal_metrics.csv)'
    )

    parser.add_argument(
        '--out-dir',
        type=str,
        default=None,
        help='Output directory (default: outputs/sig_rq1_analysis)'
    )

    parser.add_argument(
        '--engine',
        type=str,
        default=None,
        help='Filter to specific engine (e.g., godotengine/godot)'
    )

    parser.add_argument(
        '--no-resume',
        action='store_true',
        help='Start fresh, ignore checkpoint'
    )

    parser.add_argument(
        '--dry-run',
        action='store_true',
        help='Test run without actual analysis'
    )

    parser.add_argument(
        '--quiet',
        action='store_true',
        help='Reduce output verbosity'
    )

    args = parser.parse_args()

    # Setup logging
    setup_logging()

    # Determine file paths
    rq1_csv = args.rq1_csv or os.path.join(OUTPUT_DIR, "rq1_temporal_metrics.csv")
    out_dir = args.out_dir or os.path.join(OUTPUT_DIR, "sig_rq1_analysis")

    # Verify RQ1 CSV exists
    if not os.path.exists(rq1_csv):
        print(f"❌ RQ1 CSV not found: {rq1_csv}")
        print(f"   Run collect_rq1_metrics.py first to generate this file")
        sys.exit(1)

    print(f"\nConfiguration:")
    print(f"  RQ1 CSV:        {rq1_csv}")
    print(f"  Output dir:     {out_dir}")
    print(f"  Engine filter:  {args.engine or 'None (all engines)'}")
    print(f"  Resume:         {not args.no_resume}")
    print(f"  Dry run:        {args.dry_run}")

    if args.dry_run:
        print(f"\n⚠️  DRY RUN MODE - No actual analysis will be performed")

    # Run analysis
    try:
        results = run_analysis(
            rq1_csv=rq1_csv,
            out_dir=out_dir,
            engine_filter=args.engine,
            resume=(not args.no_resume),
            dry_run=args.dry_run,
            verbose=(not args.quiet)
        )

        if results:
            output_file = os.path.join(OUTPUT_DIR, "sig_rq1_complexity_metrics.csv")
            save_final_results(results, output_file)
            print(f"\n✅ Success! Analyzed {len(results)} versions")
        else:
            print(f"\n⚠️  No results to save")
            sys.exit(1)

    except KeyboardInterrupt:
        print("\n\n⏸️  Interrupted by user")
        print("   Progress saved to checkpoint - run again to resume")
        sys.exit(0)

    except Exception as e:
        logging.error(f"Fatal error: {e}", exc_info=True)
        print(f"\n❌ Fatal error: {e}")
        print("   Check sig_rq1_errors.log for details")
        sys.exit(1)


if __name__ == "__main__":
    main()
