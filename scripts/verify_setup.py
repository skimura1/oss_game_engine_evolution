"""
verify_setup.py
Verify that everything is set up correctly before running collection scripts.

This script checks:
1. Python dependencies are installed
2. GitHub token is valid
3. Repositories are cloned
4. Configuration is correct
5. Can connect to GitHub API
"""

import sys
import os

# Add project root to path for imports
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

def check_imports():
    """Check if required libraries are installed."""
    print("\n" + "="*70)
    print("1. Checking Python Dependencies")
    print("="*70)

    required = ['requests', 'pandas']
    missing = []

    for lib in required:
        try:
            __import__(lib)
            print(f"  ✅ {lib}")
        except ImportError:
            print(f"  ❌ {lib} - NOT INSTALLED")
            missing.append(lib)

    if missing:
        print(f"\n⚠️  Missing libraries: {', '.join(missing)}")
        print(f"   Install with: pip install {' '.join(missing)}")
        return False

    print("\n✅ All dependencies installed")
    return True


def check_config():
    """Check if config.py is set up correctly."""
    print("\n" + "="*70)
    print("2. Checking Configuration")
    print("="*70)

    try:
        from config import (
            GITHUB_TOKEN,
            REPOS_DIR,
            OUTPUT_DIR,
            ENGINES_RQ1,
            ENGINES_RQ2,
            validate_config
        )

        print(f"  ✅ Config file loaded")
        print(f"  ✅ Token: {GITHUB_TOKEN[:20]}..." if len(GITHUB_TOKEN) > 20 else f"  ⚠️  Token: {GITHUB_TOKEN}")
        print(f"  ✅ Repos directory: {REPOS_DIR}")
        print(f"  ✅ Output directory: {OUTPUT_DIR}")
        print(f"  ✅ RQ1 engines: {len(ENGINES_RQ1)}")
        print(f"  ✅ RQ2 engines: {len(ENGINES_RQ2)}")

        print("\nRunning config validation...")
        return validate_config()

    except Exception as e:
        print(f"  ❌ Error loading config: {e}")
        return False


def check_github_connection():
    """Check if GitHub token works."""
    print("\n" + "="*70)
    print("3. Testing GitHub Connection")
    print("="*70)

    try:
        import requests
        from config import get_api_headers, GITHUB_API_BASE

        # Test API connection
        response = requests.get(
            f"{GITHUB_API_BASE}/user",
            headers=get_api_headers()
        )

        if response.status_code == 200:
            user_data = response.json()
            print(f"  ✅ Connected to GitHub API")
            print(f"  ✅ Authenticated as: {user_data['login']}")
            print(f"  ✅ Account type: {user_data.get('type', 'Unknown')}")
            return True
        else:
            print(f"  ❌ GitHub API error: {response.status_code}")
            print(f"  Error: {response.json()}")
            return False

    except Exception as e:
        print(f"  ❌ Connection error: {e}")
        return False


def check_rate_limits():
    """Check current GitHub API rate limits."""
    print("\n" + "="*70)
    print("4. Checking API Rate Limits")
    print("="*70)

    try:
        from utils import check_rate_limit

        limits = check_rate_limit(verbose=True)

        # Check if we have enough quota to start
        core = limits.get('core', {})
        search = limits.get('search', {})

        if core.get('remaining', 0) < 100:
            print("  ⚠️  WARNING: Core API quota is low")
            return False

        if search.get('remaining', 0) < 10:
            print("  ⚠️  WARNING: Search API quota is low")
            return False

        print("  ✅ Sufficient API quota available")
        return True

    except Exception as e:
        print(f"  ❌ Error checking rate limits: {e}")
        return False


def check_repos():
    """Check if repositories are cloned."""
    print("\n" + "="*70)
    print("5. Checking Cloned Repositories")
    print("="*70)

    try:
        from config import ENGINES_RQ1, ENGINES_RQ2, get_repo_path

        # Combine all repos
        all_repos = list(ENGINES_RQ1.keys()) + ENGINES_RQ2
        unique_repos = list(set(all_repos))

        print(f"\nTotal repositories needed: {len(unique_repos)}\n")

        all_exist = True

        for repo in unique_repos:
            repo_path = get_repo_path(repo)

            if os.path.exists(repo_path):
                # Check if it's a git repo
                git_dir = os.path.join(repo_path, '.git')
                if os.path.exists(git_dir):
                    print(f"  ✅ {repo}")
                else:
                    print(f"  ⚠️  {repo} - exists but not a git repo")
                    all_exist = False
            else:
                print(f"  ❌ {repo} - NOT CLONED")
                print(f"     Clone with: git clone https://github.com/{repo}.git {repo_path}")
                all_exist = False

        if all_exist:
            print("\n✅ All repositories are cloned")
        else:
            print("\n⚠️  Some repositories are missing")

        return all_exist

    except Exception as e:
        print(f"  ❌ Error checking repos: {e}")
        return False


def check_scripts():
    """Check if collection scripts exist."""
    print("\n" + "="*70)
    print("6. Checking Collection Scripts")
    print("="*70)

    required_files = [
        'config.py',
        'utils.py',
        'collect_rq1_metrics.py',
        'collect_rq2_metrics.py',
        'run_collection.py',
    ]

    all_exist = True

    for filename in required_files:
        if os.path.exists(filename):
            print(f"  ✅ {filename}")
        else:
            print(f"  ❌ {filename} - MISSING")
            all_exist = False

    if all_exist:
        print("\n✅ All scripts present")
    else:
        print("\n⚠️  Some scripts are missing")

    return all_exist


def print_summary(results):
    """Print final summary."""
    print("\n" + "="*70)
    print("VERIFICATION SUMMARY")
    print("="*70 + "\n")

    for check, passed in results.items():
        status = "✅ PASS" if passed else "❌ FAIL"
        print(f"{check}: {status}")

    all_passed = all(results.values())

    print("\n" + "="*70)

    if all_passed:
        print("✅ All checks passed! You're ready to collect metrics.")
        print("\nNext steps:")
        print("  1. Test with dry run: python collect_rq2_metrics.py --dry-run")
        print("  2. Run RQ2 (quick): python collect_rq2_metrics.py")
        print("  3. Run RQ1 (longer): python collect_rq1_metrics.py")
        print("  4. Or run both: python run_collection.py --both")
    else:
        print("⚠️  Some checks failed. Please fix the issues above.")
        print("\nCommon fixes:")
        print("  - Install dependencies: pip install requests pandas")
        print("  - Set GitHub token in config.py")
        print("  - Clone missing repositories")

    print("="*70 + "\n")


def main():
    """Run all verification checks."""
    print("\n" + "="*70)
    print("GitHub Metrics Collection - Setup Verification")
    print("="*70)

    results = {}

    # Run checks in order
    results['Dependencies'] = check_imports()
    results['Configuration'] = check_config()
    results['GitHub Connection'] = check_github_connection()
    results['Rate Limits'] = check_rate_limits()
    results['Repositories'] = check_repos()
    results['Scripts'] = check_scripts()

    # Print summary
    print_summary(results)

    # Exit with appropriate code
    sys.exit(0 if all(results.values()) else 1)


if __name__ == "__main__":
    main()
