# config.py
# Configuration file for GitHub Metrics Collection
# OSS Game Engine Research Project

# ==============================================================================
# GITHUB API AUTHENTICATION
# ==============================================================================

# Your GitHub Personal Access Token
# Get one at: https://github.com/settings/tokens
# Required scope: public_repo (or repo for private repos)
# IMPORTANT: Keep this secret! Don't commit to git!
GITHUB_TOKEN = "ghp_your_token_here_replace_with_actual_token"

# ==============================================================================
# FILE PATHS
# ==============================================================================

# Directory where you cloned the repositories
# Adjust this to match your actual path
REPOS_DIR = "/path/to/your/repos"

# Output directory for CSV files
OUTPUT_DIR = "/path/to/your/outputs"

# ==============================================================================
# RQ1: TEMPORAL ANALYSIS - VERSION DEFINITIONS
# ==============================================================================

# Format: "owner/repo": [(version_tag, release_date_ISO8601), ...]
# Dates MUST be in ISO 8601 format: YYYY-MM-DDTHH:MM:SSZ

ENGINES_RQ1 = {
    "godotengine/godot": [
        ("v1.0", "2014-12-15T00:00:00Z"),
        ("v3.0", "2018-01-29T00:00:00Z"),
        ("v4.0", "2023-03-01T00:00:00Z"),
    ],
    "pygame/pygame": [
        ("v1.9.5", "2019-03-31T00:00:00Z"),
        ("v2.0.0", "2020-10-28T00:00:00Z"),
        ("v2.6.0", "2024-06-25T00:00:00Z"),
    ],
    "cocos2d/cocos2d-x": [
        ("v3.0", "2014-04-23T00:00:00Z"),
        ("v3.17", "2018-05-21T00:00:00Z"),
        ("v4.0", "2019-12-03T00:00:00Z"),
    ],
}

# ==============================================================================
# RQ2: CROSS-SECTIONAL ANALYSIS - ENGINE DEFINITIONS
# ==============================================================================

# List of repositories to analyze for RQ2 (current state comparison)
ENGINES_RQ2 = [
    "godotengine/godot",
    "bevyengine/bevy",
    "libgdx/libgdx",
]

# ==============================================================================
# METRICS CONFIGURATION
# ==============================================================================

# Which metrics to collect
COLLECT_STARS = True
COLLECT_CONTRIBUTORS = True
COLLECT_COMMITS = True
COLLECT_ISSUES = True
COLLECT_PRS = True

# Star collection method for Godot (has 100k+ stars)
# Options: "rest_api" (fast, limited to ~40k) or "graphql" (slow, complete)
GODOT_STAR_METHOD = "rest_api"  # Change to "graphql" if you want complete data

# ==============================================================================
# API CONFIGURATION
# ==============================================================================

# GitHub API rate limits (don't change unless you know what you're doing)
MAX_RETRIES = 3  # How many times to retry failed API calls
RETRY_DELAY = 5  # Seconds to wait between retries
REQUEST_DELAY = 0.5  # Seconds to wait between API requests (be nice to GitHub)

# API endpoints (no need to change these)
GITHUB_API_BASE = "https://api.github.com"
GITHUB_GRAPHQL_API = "https://api.github.com/graphql"

# ==============================================================================
# HELPER FUNCTIONS (for use in scripts)
# ==============================================================================

def get_repo_path(repo_name):
    """
    Get the local file path for a cloned repository.

    Args:
        repo_name: Repository in "owner/repo" format

    Returns:
        Full path to the local repository
    """
    import os
    # Replace "/" with "_" for directory name
    repo_dir = repo_name.replace("/", "_")
    return os.path.join(REPOS_DIR, repo_dir)

def get_api_headers():
    """
    Get the headers for GitHub API requests.

    Returns:
        Dictionary of headers including authentication
    """
    return {
        "Authorization": f"token {GITHUB_TOKEN}",
        "Accept": "application/vnd.github.v3+json"
    }

def get_star_headers():
    """
    Get headers specifically for stargazer API (includes timestamps).

    Returns:
        Dictionary of headers for stargazer API
    """
    return {
        "Authorization": f"token {GITHUB_TOKEN}",
        "Accept": "application/vnd.github.star+json"
    }

# ==============================================================================
# VALIDATION
# ==============================================================================

def validate_config():
    """
    Validate that the configuration is set up correctly.
    Prints warnings if something looks wrong.
    """
    import os

    print("Validating configuration...")

    # Check if token is set
    if GITHUB_TOKEN == "ghp_your_token_here_replace_with_actual_token":
        print("⚠️  WARNING: GitHub token not set! Replace 'ghp_your_token_here_replace_with_actual_token' with your actual token.")
        return False

    if not GITHUB_TOKEN.startswith("ghp_") and not GITHUB_TOKEN.startswith("github_pat_"):
        print("⚠️  WARNING: GitHub token format looks incorrect. Should start with 'ghp_' or 'github_pat_'")

    # Check if repos directory exists
    if not os.path.exists(REPOS_DIR):
        print(f"⚠️  WARNING: Repos directory doesn't exist: {REPOS_DIR}")
        print(f"   Create it with: mkdir -p {REPOS_DIR}")
        return False

    # Check if output directory exists (create if not)
    if not os.path.exists(OUTPUT_DIR):
        print(f"📁 Creating output directory: {OUTPUT_DIR}")
        os.makedirs(OUTPUT_DIR, exist_ok=True)

    # Check if repos are cloned
    all_repos = list(ENGINES_RQ1.keys()) + ENGINES_RQ2
    unique_repos = list(set(all_repos))

    missing_repos = []
    for repo in unique_repos:
        repo_path = get_repo_path(repo)
        if not os.path.exists(repo_path):
            missing_repos.append(repo)

    if missing_repos:
        print(f"⚠️  WARNING: {len(missing_repos)} repositories not cloned yet:")
        for repo in missing_repos:
            print(f"   - {repo}")
            print(f"     Clone with: git clone https://github.com/{repo}.git {get_repo_path(repo)}")
        return False

    print("✅ Configuration looks good!")
    return True

# ==============================================================================
# USAGE EXAMPLE
# ==============================================================================

if __name__ == "__main__":
    # If you run this file directly, it will validate your configuration
    print("=" * 60)
    print("GitHub Metrics Collection - Configuration File")
    print("=" * 60)
    print()

    validate_config()

    print()
    print("Configuration Summary:")
    print(f"  Repos directory: {REPOS_DIR}")
    print(f"  Output directory: {OUTPUT_DIR}")
    print(f"  RQ1 engines: {len(ENGINES_RQ1)}")
    print(f"  RQ1 versions: {sum(len(v) for v in ENGINES_RQ1.values())}")
    print(f"  RQ2 engines: {len(ENGINES_RQ2)}")
    print(f"  Godot star method: {GODOT_STAR_METHOD}")
    print()
    print("To use this config in your scripts:")
    print("  from config import *")
    print()
