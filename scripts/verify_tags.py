#!/usr/bin/env python
"""
Verify that all git tags in RQ1 data exist in the repositories.
Helps identify tag format issues before running the full analysis.
"""

import subprocess
import sys
import os
import pandas as pd
from pathlib import Path

# Add project root to path for imports
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from config import OUTPUT_DIR, get_repo_path


# Tag format mappings (same as in sig_rq1_temporal.py)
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
}


def check_tag_exists(repo_path: str, version_tag: str, engine: str) -> tuple[bool, str]:
    """
    Check if a tag exists in the repository.
    Returns (exists, actual_tag_used)
    """
    # Check explicit mapping first
    if engine in TAG_FORMAT_MAP and version_tag in TAG_FORMAT_MAP[engine]:
        mapped_tag = TAG_FORMAT_MAP[engine][version_tag]
        try:
            result = subprocess.run(
                ["git", "tag", "-l", mapped_tag],
                cwd=repo_path,
                check=True,
                capture_output=True,
                text=True
            )
            if result.stdout.strip() == mapped_tag:
                return True, mapped_tag
        except subprocess.CalledProcessError:
            pass

    # Try different tag formats
    tag_variants = [version_tag]
    if version_tag.startswith('v'):
        tag_variants.append(version_tag[1:])
    else:
        tag_variants.append(f'v{version_tag}')

    for tag in tag_variants:
        try:
            result = subprocess.run(
                ["git", "tag", "-l", tag],
                cwd=repo_path,
                check=True,
                capture_output=True,
                text=True
            )
            if result.stdout.strip() == tag:
                return True, tag
        except subprocess.CalledProcessError:
            continue

    return False, version_tag


def main():
    """Verify all tags in RQ1 data."""
    rq1_csv = Path(OUTPUT_DIR) / "rq1_temporal_metrics.csv"

    if not rq1_csv.exists():
        print(f"❌ RQ1 CSV not found: {rq1_csv}")
        sys.exit(1)

    print("Verifying git tags for RQ1 temporal data...\n")

    df = pd.read_csv(rq1_csv)

    all_good = True
    for _, row in df.iterrows():
        engine = row['engine']
        version = row['version']
        repo_path = get_repo_path(engine)

        if not Path(repo_path).exists():
            print(f"❌ {engine:30s} {version:10s} - Repository not found: {repo_path}")
            all_good = False
            continue

        exists, actual_tag = check_tag_exists(repo_path, version, engine)

        if exists:
            if actual_tag != version:
                print(f"⚠️  {engine:30s} {version:10s} - Found as '{actual_tag}' (different format)")
            else:
                print(f"✅ {engine:30s} {version:10s} - OK")
        else:
            print(f"❌ {engine:30s} {version:10s} - Tag not found!")
            all_good = False

    print()
    if all_good:
        print("✅ All tags verified successfully!")
        print("   You can now run: python sig_rq1_temporal.py")
    else:
        print("❌ Some tags are missing or repositories not cloned!")
        sys.exit(1)


if __name__ == "__main__":
    main()
