#!/usr/bin/env python
"""
SIG Complexity Analysis for RQ2 Cross-Sectional Data

This script analyzes the current state of game engines for cross-sectional comparison (RQ2).
Unlike RQ1, this doesn't need to checkout different versions - it analyzes the current HEAD.

Usage:
    python sig_rq2_cross_sectional.py [options]

Examples:
    # Analyze all RQ2 engines
    python sig_rq2_cross_sectional.py

    # Analyze specific engine only
    python sig_rq2_cross_sectional.py --engine godotengine/godot

    # Dry run
    python sig_rq2_cross_sectional.py --dry-run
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
from datetime import datetime

import pandas as pd

# Add project root to path for imports
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../..')))
import lizard

from config import REPOS_DIR, OUTPUT_DIR, ENGINES_RQ2, get_repo_path


# ==============================================================================
# LOGGING SETUP
# ==============================================================================

def setup_logging(log_file: str = "sig_rq2_errors.log") -> None:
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
# COMPLEXITY ANALYSIS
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


def analyze_file_with_lizard(path: str, engine: str) -> List[FunctionRecord]:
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

    # 3★: somewhat balanced
    if p_vhigh <= 20.0 and (p_high + p_vhigh) <= 40.0:
        return 3.0

    # 2★: lots of complex code
    if p_vhigh <= 35.0:
        return 2.0

    # 1★: very large share in Very High
    return 1.0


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


def get_current_branch(repo_path: str) -> Optional[str]:
    """Get the current branch name."""
    try:
        result = subprocess.run(
            ["git", "rev-parse", "--abbrev-ref", "HEAD"],
            cwd=repo_path,
            check=True,
            capture_output=True,
            text=True
        )
        return result.stdout.strip()
    except subprocess.CalledProcessError:
        return None


# ==============================================================================
# ENGINE ANALYSIS
# ==============================================================================

def analyze_engine(
    engine: str,
    out_dir: str,
    dry_run: bool = False,
    verbose: bool = True
) -> Optional[Dict]:
    """
    Analyze a single engine at its current state.

    Args:
        engine: Engine name (e.g., "godotengine/godot")
        out_dir: Output directory for results
        dry_run: If True, don't actually analyze
        verbose: If True, print detailed progress

    Returns:
        Dictionary with summary metrics, or None if failed
    """
    repo_path = get_repo_path(engine)

    if verbose:
        print(f"\n   📊 Analyzing {engine}")

    # Verify repo exists
    if not os.path.exists(repo_path):
        logging.error(f"Repository not found: {repo_path}")
        print(f"      ❌ Repository not found: {repo_path}")
        return None

    # Get current state info
    commit_hash = get_current_commit_hash(repo_path) if not dry_run else "dry-run"
    branch = get_current_branch(repo_path) if not dry_run else "dry-run"
    analysis_date = datetime.now().isoformat()

    if verbose and not dry_run:
        print(f"      Current branch: {branch}")
        print(f"      Current commit: {commit_hash[:8]}")

    if dry_run:
        print(f"      [DRY RUN] Would analyze files in {repo_path}")
        # Return mock data
        return {
            'engine': engine,
            'analysis_date': analysis_date,
            'commit_hash': commit_hash,
            'branch': branch,
            'total_loc': 50000,
            'loc_low': 30000,
            'loc_moderate': 10000,
            'loc_high': 7500,
            'loc_very_high': 2500,
            'pct_low': 60.0,
            'pct_moderate': 20.0,
            'pct_high': 15.0,
            'pct_very_high': 5.0,
            'sig_stars': 3.0,
            'num_functions': 5000,
            'num_files': 1000,
        }

    # Get file extensions for this engine
    allowed_exts = set(ENGINE_FILE_EXTENSIONS.get(engine, [".c", ".cpp", ".h", ".py"]))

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
        logging.warning(f"No source files found for {engine}")
        return None

    print(f"      Found {len(files)} source files")

    # Analyze all files
    print(f"      Analyzing with lizard...")
    all_functions: List[FunctionRecord] = []

    start_time = time.time()
    for idx, fpath in enumerate(files, start=1):
        recs = analyze_file_with_lizard(fpath, engine)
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
    engine_slug = engine.replace("/", "_")
    functions_csv = os.path.join(out_dir, f"{engine_slug}_functions.csv")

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
        'engine': engine,
        'analysis_date': analysis_date,
        'commit_hash': commit_hash,
        'branch': branch,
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

def run_analysis(
    out_dir: str,
    engine_filter: Optional[str] = None,
    dry_run: bool = False,
    verbose: bool = True
) -> List[Dict]:
    """
    Run SIG complexity analysis for all RQ2 engines.

    Args:
        out_dir: Output directory
        engine_filter: If provided, only analyze this engine
        dry_run: If True, don't actually analyze
        verbose: If True, print detailed progress

    Returns:
        List of result dictionaries
    """
    print(f"\n{'='*70}")
    print("SIG Complexity Analysis for RQ2 Cross-Sectional Data")
    print(f"{'='*70}")

    # Create output directory
    os.makedirs(out_dir, exist_ok=True)

    # Filter engines if requested
    engines = [engine_filter] if engine_filter else ENGINES_RQ2

    print(f"\n📊 Analyzing {len(engines)} engine(s)")
    for engine in engines:
        print(f"   - {engine}")

    # Analyze each engine
    results = []
    start_time = time.time()

    for idx, engine in enumerate(engines, 1):
        print(f"\n{'='*70}")
        print(f"Engine {idx}/{len(engines)}: {engine}")
        print(f"{'='*70}")

        result = analyze_engine(engine, out_dir, dry_run, verbose)

        if result:
            results.append(result)
        else:
            print(f"   ⚠️  Failed to analyze {engine}")

    # Final summary
    elapsed = time.time() - start_time
    print(f"\n{'='*70}")
    print("Analysis Complete!")
    print(f"{'='*70}")
    print(f"Engines analyzed: {len(results)}/{len(engines)}")
    print(f"Total time: {elapsed/60:.1f} minutes")
    if results:
        print(f"Average time per engine: {elapsed/len(results):.1f} seconds")

    return results


def save_final_results(results: List[Dict], output_file: str) -> None:
    """Save final consolidated results."""
    try:
        df = pd.DataFrame(results)

        # Sort by engine name
        df = df.sort_values('engine')

        # Save to CSV
        df.to_csv(output_file, index=False)

        print(f"\n💾 Final results saved to: {output_file}")
        print(f"\n📊 Summary statistics:")
        print(df[['engine', 'total_loc', 'pct_low', 'pct_very_high', 'sig_stars']].to_string(index=False))

    except Exception as e:
        logging.error(f"Error saving final results: {e}")
        print(f"\n❌ Error saving results: {e}")


# ==============================================================================
# CLI
# ==============================================================================

def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="SIG Complexity Analysis for RQ2 Cross-Sectional Data",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Analyze all RQ2 engines
  python sig_rq2_cross_sectional.py

  # Analyze specific engine
  python sig_rq2_cross_sectional.py --engine godotengine/godot

  # Dry run
  python sig_rq2_cross_sectional.py --dry-run
        """
    )

    parser.add_argument(
        '--out-dir',
        type=str,
        default=None,
        help='Output directory (default: outputs/sig_rq2_analysis)'
    )

    parser.add_argument(
        '--engine',
        type=str,
        default=None,
        help='Filter to specific engine (e.g., godotengine/godot)'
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

    # Determine output directory
    out_dir = args.out_dir or os.path.join(OUTPUT_DIR, "sig_rq2_analysis")

    print(f"\nConfiguration:")
    print(f"  Output dir:     {out_dir}")
    print(f"  Engine filter:  {args.engine or 'None (all engines)'}")
    print(f"  Dry run:        {args.dry_run}")

    if args.dry_run:
        print(f"\n⚠️  DRY RUN MODE - No actual analysis will be performed")

    # Run analysis
    try:
        results = run_analysis(
            out_dir=out_dir,
            engine_filter=args.engine,
            dry_run=args.dry_run,
            verbose=(not args.quiet)
        )

        if results:
            output_file = os.path.join(OUTPUT_DIR, "sig_rq2_complexity_metrics.csv")
            save_final_results(results, output_file)
            print(f"\n✅ Success! Analyzed {len(results)} engine(s)")
        else:
            print(f"\n⚠️  No results to save")
            sys.exit(1)

    except KeyboardInterrupt:
        print("\n\n⏸️  Interrupted by user")
        sys.exit(0)

    except Exception as e:
        logging.error(f"Fatal error: {e}", exc_info=True)
        print(f"\n❌ Fatal error: {e}")
        print("   Check sig_rq2_errors.log for details")
        sys.exit(1)


if __name__ == "__main__":
    main()
