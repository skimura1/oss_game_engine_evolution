#!/usr/bin/env python
"""
Compute SIG-style complexity profiles and an example star rating using lizard.

- Recursively scans one or more paths.
- Uses lizard to get per-function:
    * cyclomatic_complexity (CCN / VG)
    * nloc (non-comment LOC)
- Buckets functions into SIG complexity risk categories based on CCN:
    * 1–10   : Low
    * 11–20  : Moderate
    * 21–50  : High
    * > 50   : Very High
- Sums LOC per risk category and computes percentages.
- Computes an example 1–5 "SIG-like" star score from the quality profile.
- Writes:
    * functions.csv  – one row per function
    * summary.json   – profile + example star rating

Usage (typical):

    python sig_complexity_rating.py /path/to/project \
        --ext .cs .cpp .h \
        --exclude-dir .git .vs bin obj node_modules \
        --max-file-size-kb 1024 \
        --out analysis_out
"""

import argparse
import csv
import json
import os
import sys
from dataclasses import dataclass, asdict
from typing import Dict, List, Iterable, Tuple, Set, Optional

import lizard  # pip install lizard


# ========================
# Data structures
# ========================

@dataclass
class FunctionRecord:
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


# ========================
# Helpers
# ========================

def classify_risk_category(ccn: int) -> str:
    """
    SIG complexity risk categories, per Joost Visser's SIG quality model slides:
      1–10:  Low
      11–20: Moderate
      21–50: High
      >50 : Very High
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
    max_file_size_kb: Optional[int] = None,
) -> Iterable[str]:
    """
    Yield source file paths under the given paths, respecting extension,
    excluded directories, and max file size filters.
    """
    if allowed_exts:
        allowed_exts = {ext.lower() for ext in allowed_exts}
    else:
        allowed_exts = set()

    exclude_dirs = set(exclude_dirs or [])

    max_bytes = max_file_size_kb * 1024 if max_file_size_kb is not None else None

    for root_path in paths:
        if os.path.isfile(root_path):
            if _file_ok(root_path, allowed_exts, max_bytes):
                yield root_path
            continue

        for dirpath, dirnames, filenames in os.walk(root_path):
            # Filter out excluded dirs in-place so walk doesn't descend into them
            dirnames[:] = [
                d for d in dirnames
                if d not in exclude_dirs
            ]

            for fname in filenames:
                fpath = os.path.join(dirpath, fname)
                if _file_ok(fpath, allowed_exts, max_bytes):
                    yield fpath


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


def analyze_file_with_lizard(path: str) -> List[FunctionRecord]:
    """
    Run lizard on a single file and return FunctionRecord objects.
    """
    records: List[FunctionRecord] = []
    try:
        info = lizard.analyze_file(path)
    except Exception as e:
        # If lizard can't parse a file, we just skip it.
        print(f"[WARN] Failed to analyze {path}: {e}", file=sys.stderr)
        return records

    for func in info.function_list:
        ccn = getattr(func, "cyclomatic_complexity", None)
        nloc = getattr(func, "nloc", None)
        if ccn is None or nloc is None:
            continue

        risk = classify_risk_category(ccn)

        record = FunctionRecord(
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
    EXAMPLE mapping from SIG-style complexity quality profile to a 1–5 star rating.

    *** THIS IS NOT THE OFFICIAL CALIBRATED SIG TABLE. ***
    Replace this function with the exact thresholds your course / paper provides.

    The idea:
      - A lot of LOC in Low, very little in Very High  -> high stars
      - A lot of LOC in Very High or High              -> low stars
    """
    if profile.total_loc == 0:
        return 3.0  # neutral / unknown

    p_low = profile.pct_low
    p_mod = profile.pct_moderate
    p_high = profile.pct_high
    p_vhigh = profile.pct_very_high

    # Example heuristic; tune to match your assignment:
    # 5★: at least 80% in Low, <= 5% in Very High
    if p_low >= 80.0 and p_vhigh <= 5.0:
        return 5.0

    # 4★: at least 65% in Low, <= 10% in Very High, and High+VeryHigh <= 25%
    if p_low >= 65.0 and p_vhigh <= 10.0 and (p_high + p_vhigh) <= 25.0:
        return 4.0

    # 3★: somewhat balanced, but not great. Most code not in Very High.
    if p_vhigh <= 20.0 and (p_high + p_vhigh) <= 40.0:
        return 3.0

    # 2★: lots of complex code
    if p_vhigh <= 35.0:
        return 2.0

    # 1★: very large share in Very High
    return 1.0


def write_functions_csv(path: str, functions: List[FunctionRecord]) -> None:
    fieldnames = [
        "file",
        "function",
        "long_name",
        "start_line",
        "nloc",
        "ccn",
        "token_count",
        "parameter_count",
        "risk_category",
    ]
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for rec in functions:
            writer.writerow(asdict(rec))


def write_summary_json(path: str, profile: ComplexityProfile, stars: float) -> None:
    data = {
        "total_loc": profile.total_loc,
        "loc_by_risk": {
            "Low": profile.loc_low,
            "Moderate": profile.loc_moderate,
            "High": profile.loc_high,
            "Very High": profile.loc_very_high,
        },
        "pct_by_risk": {
            "Low": profile.pct_low,
            "Moderate": profile.pct_moderate,
            "High": profile.pct_high,
            "Very High": profile.pct_very_high,
        },
        "example_sig_like_stars": stars,
        "notes": (
            "The star rating here is a heuristic example. "
            "Replace compute_sig_stars_from_profile() with "
            "the official SIG thresholds from your course or paper."
        ),
    }
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


# ========================
# CLI
# ========================

def parse_args(argv: List[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Compute SIG-style complexity profiles using lizard."
    )
    parser.add_argument(
        "paths",
        nargs="+",
        help="Files or directories to analyze.",
    )
    parser.add_argument(
        "--ext",
        nargs="+",
        default=None,
        help="Allowed file extensions (e.g. --ext .cs .cpp .h). "
             "If omitted, all extensions are included.",
    )
    parser.add_argument(
        "--exclude-dir",
        nargs="+",
        default=[],
        help="Directory names to exclude from traversal (e.g. .git obj bin).",
    )
    parser.add_argument(
        "--max-file-size-kb",
        type=int,
        default=None,
        help="Skip files larger than this size (in KB).",
    )
    parser.add_argument(
        "--progress-every",
        type=int,
        default=100,
        help="Print progress every N files (default: 100).",
    )
    parser.add_argument(
        "--out",
        required=True,
        help="Output directory to write results into.",
    )
    return parser.parse_args(argv)


def main(argv: List[str]) -> int:
    args = parse_args(argv)

    out_dir = args.out
    os.makedirs(out_dir, exist_ok=True)

    allowed_exts = set(args.ext) if args.ext else None
    exclude_dirs = set(args.exclude_dir or [])
    max_kb = args.max_file_size_kb

    print("[INFO] Collecting source files...", file=sys.stderr)
    files = list(iter_source_files(args.paths, allowed_exts, exclude_dirs, max_kb))
    print(f"[INFO] Found {len(files)} source files to analyze.", file=sys.stderr)

    all_functions: List[FunctionRecord] = []
    for idx, fpath in enumerate(files, start=1):
        recs = analyze_file_with_lizard(fpath)
        all_functions.extend(recs)

        if args.progress_every and idx % args.progress_every == 0:
            print(
                f"[INFO] Analyzed {idx}/{len(files)} files "
                f"({len(all_functions)} functions so far)...",
                file=sys.stderr,
            )

    print(
        f"[INFO] Finished analysis. Total functions: {len(all_functions)}",
        file=sys.stderr,
    )

    profile = build_complexity_profile(all_functions)
    stars = compute_sig_stars_from_profile(profile)

    print("[INFO] Complexity profile:", file=sys.stderr)
    print(
        f"  Total LOC         : {profile.total_loc}\n"
        f"  Low      LOC / %  : {profile.loc_low} / {profile.pct_low:.2f}%\n"
        f"  Moderate LOC / %  : {profile.loc_moderate} / {profile.pct_moderate:.2f}%\n"
        f"  High     LOC / %  : {profile.loc_high} / {profile.pct_high:.2f}%\n"
        f"  VeryHigh LOC / %  : {profile.loc_very_high} / {profile.pct_very_high:.2f}%",
        file=sys.stderr,
    )
    print(f"[INFO] Example SIG-like star rating: {stars:.1f}", file=sys.stderr)

    # Write outputs
    functions_csv = os.path.join(out_dir, "functions.csv")
    summary_json = os.path.join(out_dir, "summary.json")
    write_functions_csv(functions_csv, all_functions)
    write_summary_json(summary_json, profile, stars)

    print(f"[INFO] Wrote function details to: {functions_csv}", file=sys.stderr)
    print(f"[INFO] Wrote summary to:        {summary_json}", file=sys.stderr)

    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
