"""
utils.py
Helper functions for GitHub metrics collection scripts.

This module provides:
- API request handling with retry logic
- Rate limit checking and waiting
- GitHub star collection (REST API and GraphQL)
- Git command execution
- Checkpoint saving/loading for crash recovery
"""

import requests
import subprocess
import json
import time
import os
import pandas as pd
from datetime import datetime, timezone
from typing import Optional, Dict, Any, List, Tuple
from config import (
    GITHUB_TOKEN,
    GITHUB_API_BASE,
    GITHUB_GRAPHQL_API,
    MAX_RETRIES,
    RETRY_DELAY,
    REQUEST_DELAY,
    get_api_headers,
    get_star_headers,
)


# ==============================================================================
# RATE LIMIT MANAGEMENT
# ==============================================================================

def check_rate_limit(verbose: bool = True) -> Dict[str, Any]:
    """
    Check current GitHub API rate limit status.

    Args:
        verbose: If True, print rate limit status

    Returns:
        Dictionary with rate limit information
    """
    try:
        response = requests.get(
            f"{GITHUB_API_BASE}/rate_limit",
            headers=get_api_headers()
        )
        response.raise_for_status()
        data = response.json()

        core = data['resources']['core']
        search = data['resources']['search']
        graphql = data['resources']['graphql']

        if verbose:
            print(f"\n{'='*60}")
            print("GitHub API Rate Limit Status:")
            print(f"{'='*60}")
            print(f"Core API:    {core['remaining']:4d}/{core['limit']:4d} remaining "
                  f"(resets at {_format_reset_time(core['reset'])})")
            print(f"Search API:  {search['remaining']:4d}/{search['limit']:4d} remaining "
                  f"(resets at {_format_reset_time(search['reset'])})")
            print(f"GraphQL API: {graphql['remaining']:4d}/{graphql['limit']:4d} remaining "
                  f"(resets at {_format_reset_time(graphql['reset'])})")
            print(f"{'='*60}\n")

        return data['resources']

    except Exception as e:
        print(f"Warning: Could not check rate limit: {e}")
        return {}


def wait_for_rate_limit(min_remaining: int = 100, api_type: str = 'core') -> None:
    """
    Wait if rate limit is too low.

    Args:
        min_remaining: Minimum requests that should remain before proceeding
        api_type: Type of API to check ('core', 'search', or 'graphql')
    """
    try:
        limits = check_rate_limit(verbose=False)
        if not limits:
            return

        api_limits = limits.get(api_type, {})
        remaining = api_limits.get('remaining', 1000)
        reset_time = api_limits.get('reset', 0)

        if remaining < min_remaining:
            wait_seconds = reset_time - int(time.time()) + 10  # Add 10s buffer
            if wait_seconds > 0:
                print(f"\n⏳ Rate limit low ({remaining} remaining). Waiting {wait_seconds}s until reset...")
                time.sleep(wait_seconds)
                print("✅ Rate limit reset. Continuing...\n")

    except Exception as e:
        print(f"Warning: Could not check rate limit: {e}")


def _format_reset_time(reset_timestamp: int) -> str:
    """Format Unix timestamp as readable time."""
    return datetime.fromtimestamp(reset_timestamp).strftime('%H:%M:%S')


# ==============================================================================
# API REQUEST HANDLING
# ==============================================================================

def make_api_request(
    url: str,
    params: Optional[Dict[str, Any]] = None,
    headers: Optional[Dict[str, str]] = None,
    max_retries: int = MAX_RETRIES
) -> Optional[requests.Response]:
    """
    Make a GitHub API request with retry logic and rate limit handling.

    Args:
        url: API endpoint URL
        params: Query parameters
        headers: Request headers (defaults to standard API headers)
        max_retries: Maximum number of retry attempts

    Returns:
        Response object if successful, None otherwise
    """
    if headers is None:
        headers = get_api_headers()

    for attempt in range(max_retries):
        try:
            time.sleep(REQUEST_DELAY)  # Be nice to GitHub

            response = requests.get(url, params=params, headers=headers)

            # Handle rate limiting
            if response.status_code == 403 and 'rate limit' in response.text.lower():
                print(f"⚠️  Rate limit exceeded. Waiting before retry...")
                wait_for_rate_limit(min_remaining=200)
                continue

            # Handle other errors
            if response.status_code == 404:
                print(f"⚠️  Resource not found: {url}")
                return None

            response.raise_for_status()
            return response

        except requests.exceptions.RequestException as e:
            if attempt < max_retries - 1:
                wait_time = RETRY_DELAY * (2 ** attempt)  # Exponential backoff
                print(f"⚠️  Request failed (attempt {attempt + 1}/{max_retries}): {e}")
                print(f"   Retrying in {wait_time}s...")
                time.sleep(wait_time)
            else:
                print(f"❌ Request failed after {max_retries} attempts: {e}")
                return None

    return None


def make_graphql_request(
    query: str,
    variables: Dict[str, Any],
    max_retries: int = MAX_RETRIES
) -> Optional[Dict[str, Any]]:
    """
    Make a GitHub GraphQL API request with retry logic.

    Args:
        query: GraphQL query string
        variables: Query variables
        max_retries: Maximum number of retry attempts

    Returns:
        Response data if successful, None otherwise
    """
    headers = {
        "Authorization": f"bearer {GITHUB_TOKEN}",
        "Content-Type": "application/json"
    }

    for attempt in range(max_retries):
        try:
            time.sleep(REQUEST_DELAY)

            response = requests.post(
                GITHUB_GRAPHQL_API,
                json={"query": query, "variables": variables},
                headers=headers
            )

            # Handle rate limiting
            if response.status_code == 403:
                print(f"⚠️  Rate limit exceeded. Waiting before retry...")
                wait_for_rate_limit(min_remaining=200, api_type='graphql')
                continue

            response.raise_for_status()
            data = response.json()

            if 'errors' in data:
                print(f"⚠️  GraphQL errors: {data['errors']}")
                return None

            return data

        except requests.exceptions.RequestException as e:
            if attempt < max_retries - 1:
                wait_time = RETRY_DELAY * (2 ** attempt)
                print(f"⚠️  GraphQL request failed (attempt {attempt + 1}/{max_retries}): {e}")
                print(f"   Retrying in {wait_time}s...")
                time.sleep(wait_time)
            else:
                print(f"❌ GraphQL request failed after {max_retries} attempts: {e}")
                return None

    return None


# ==============================================================================
# STAR COLLECTION (REST API)
# ==============================================================================

def get_stars_rest_api(
    repo: str,
    target_date: str,
    max_pages: int = 400
) -> Tuple[int, bool]:
    """
    Get cumulative star count at a specific date using REST API.

    This method is fast but limited by pagination. For repos with >40k stars,
    it will return the count from the first 40k stars only.

    Args:
        repo: Repository in "owner/repo" format
        target_date: ISO 8601 date string (e.g., "2023-03-01T00:00:00Z")
        max_pages: Maximum pages to fetch (100 stars per page = 40k stars)

    Returns:
        Tuple of (star_count, is_complete)
        - star_count: Number of stars before target_date
        - is_complete: True if all stars were counted, False if truncated
    """
    print(f"      Fetching stars for {repo} (REST API)...")

    target_dt = datetime.fromisoformat(target_date.replace('Z', '+00:00'))
    star_count = 0
    page = 1
    is_complete = True

    while page <= max_pages:
        url = f"{GITHUB_API_BASE}/repos/{repo}/stargazers"
        params = {'page': page, 'per_page': 100}

        response = make_api_request(url, params=params, headers=get_star_headers())

        if not response:
            print(f"      ⚠️  Failed to fetch page {page}, stopping here")
            is_complete = False
            break

        stars = response.json()

        if not stars:
            # No more stars, we got them all
            break

        # Count stars before target date
        for star in stars:
            starred_at = datetime.fromisoformat(star['starred_at'].replace('Z', '+00:00'))
            if starred_at <= target_dt:
                star_count += 1
            else:
                # Stars are in chronological order, so we're done
                return star_count, is_complete

        # Check if there are more pages
        if 'Link' not in response.headers or 'rel="next"' not in response.headers['Link']:
            # No more pages
            break

        page += 1

        # Progress indicator every 10 pages
        if page % 10 == 0:
            print(f"      ... processed {page * 100} stars so far")

    # If we hit max_pages and there might be more
    if page > max_pages:
        is_complete = False
        print(f"      ⚠️  Reached pagination limit ({max_pages * 100} stars). Count may be incomplete.")

    return star_count, is_complete


# ==============================================================================
# STAR COLLECTION (GRAPHQL)
# ==============================================================================

def get_stars_graphql(repo: str, target_date: str) -> int:
    """
    Get cumulative star count at a specific date using GraphQL API.

    This method is complete (gets all stars) but much slower than REST API.
    Use for repos with >40k stars where accuracy is critical.

    Args:
        repo: Repository in "owner/repo" format
        target_date: ISO 8601 date string

    Returns:
        Number of stars before target_date
    """
    owner, name = repo.split('/')
    print(f"      Fetching stars for {repo} (GraphQL - this may take a while)...")

    target_dt = datetime.fromisoformat(target_date.replace('Z', '+00:00'))
    star_count = 0
    cursor = None
    has_next_page = True
    total_fetched = 0

    query = """
    query($owner: String!, $name: String!, $cursor: String) {
      repository(owner: $owner, name: $name) {
        stargazers(first: 100, after: $cursor) {
          edges {
            starredAt
          }
          pageInfo {
            endCursor
            hasNextPage
          }
        }
      }
    }
    """

    while has_next_page:
        variables = {
            "owner": owner,
            "name": name,
            "cursor": cursor
        }

        data = make_graphql_request(query, variables)

        if not data or 'data' not in data:
            print(f"      ⚠️  GraphQL query failed, returning partial count")
            break

        stargazers = data['data']['repository']['stargazers']
        edges = stargazers['edges']

        # Count stars before target date
        for edge in edges:
            starred_at = datetime.fromisoformat(edge['starredAt'].replace('Z', '+00:00'))
            if starred_at <= target_dt:
                star_count += 1

        # Update pagination
        cursor = stargazers['pageInfo']['endCursor']
        has_next_page = stargazers['pageInfo']['hasNextPage']

        total_fetched += len(edges)

        # Progress indicator every 1000 stars
        if total_fetched % 1000 == 0:
            print(f"      ... processed {total_fetched} stars so far ({star_count} before target date)")

    return star_count


# ==============================================================================
# GIT COMMANDS
# ==============================================================================

def get_git_metric(repo_path: str, command: List[str]) -> Optional[int]:
    """
    Execute a git command and return integer result.

    Args:
        repo_path: Path to the git repository
        command: Git command as list of arguments (excluding 'git')

    Returns:
        Integer result from command, or None if failed
    """
    try:
        result = subprocess.run(
            ['git', '-C', repo_path] + command,
            capture_output=True,
            text=True,
            timeout=60  # 60 second timeout
        )

        if result.returncode != 0:
            print(f"      ⚠️  Git command failed: {result.stderr.strip()}")
            return None

        # Parse integer from output
        output = result.stdout.strip()
        return int(output) if output else 0

    except subprocess.TimeoutExpired:
        print(f"      ⚠️  Git command timed out")
        return None
    except ValueError:
        print(f"      ⚠️  Could not parse git output as integer: {result.stdout}")
        return None
    except Exception as e:
        print(f"      ⚠️  Git command error: {e}")
        return None


def get_contributors_count(repo_path: str, before_date: Optional[str] = None) -> Optional[int]:
    """
    Get count of unique contributors.

    Args:
        repo_path: Path to the git repository
        before_date: Optional ISO date to count contributors before this date

    Returns:
        Number of unique contributors
    """
    command = ['shortlog', '-sn']

    if before_date:
        command.append(f'--before={before_date}')
    else:
        command.append('--all')

    try:
        result = subprocess.run(
            ['git', '-C', repo_path] + command,
            capture_output=True,
            text=True,
            timeout=60
        )

        if result.returncode != 0:
            print(f"      ⚠️  Git command failed: {result.stderr.strip()}")
            return None

        # Count lines in output (each line is a contributor)
        lines = result.stdout.strip().split('\n')
        return len([line for line in lines if line.strip()])

    except Exception as e:
        print(f"      ⚠️  Error counting contributors: {e}")
        return None


def get_commits_count(repo_path: str, before_date: Optional[str] = None) -> Optional[int]:
    """
    Get total commit count.

    Args:
        repo_path: Path to the git repository
        before_date: Optional ISO date to count commits before this date

    Returns:
        Number of commits
    """
    command = ['rev-list', '--count']

    if before_date:
        command.append(f'--before={before_date}')
        command.append('HEAD')
    else:
        command.append('--all')

    return get_git_metric(repo_path, command)


# ==============================================================================
# GITHUB API METRICS
# ==============================================================================

def get_search_count(query: str) -> Optional[int]:
    """
    Get count from GitHub search API.

    Args:
        query: Search query string

    Returns:
        Total count of search results, or None if failed
    """
    url = f"{GITHUB_API_BASE}/search/issues"
    params = {'q': query, 'per_page': 1}  # We only need the count

    response = make_api_request(url, params=params)

    if not response:
        return None

    data = response.json()
    return data.get('total_count', 0)


def get_repo_info(repo: str) -> Optional[Dict[str, Any]]:
    """
    Get repository information from GitHub API.

    Args:
        repo: Repository in "owner/repo" format

    Returns:
        Repository data dictionary, or None if failed
    """
    url = f"{GITHUB_API_BASE}/repos/{repo}"

    response = make_api_request(url)

    if not response:
        return None

    return response.json()


# ==============================================================================
# CHECKPOINT MANAGEMENT
# ==============================================================================

def save_checkpoint(data: List[Dict[str, Any]], filename: str) -> None:
    """
    Save intermediate results to CSV checkpoint file.

    Args:
        data: List of dictionaries containing metrics data
        filename: Output filename (will be saved in current directory)
    """
    try:
        df = pd.DataFrame(data)
        checkpoint_file = filename.replace('.csv', '_checkpoint.csv')
        df.to_csv(checkpoint_file, index=False)
        print(f"\n💾 Checkpoint saved to: {checkpoint_file}")
    except Exception as e:
        print(f"\n⚠️  Failed to save checkpoint: {e}")


def load_checkpoint(filename: str) -> Optional[List[Dict[str, Any]]]:
    """
    Load partial results from checkpoint file if it exists.

    Args:
        filename: Checkpoint filename to load

    Returns:
        List of dictionaries from checkpoint, or None if no checkpoint exists
    """
    checkpoint_file = filename.replace('.csv', '_checkpoint.csv')

    if not os.path.exists(checkpoint_file):
        return None

    try:
        df = pd.read_csv(checkpoint_file)
        print(f"\n📂 Loaded checkpoint from: {checkpoint_file}")
        print(f"   Found {len(df)} existing records")
        return df.to_dict('records')
    except Exception as e:
        print(f"\n⚠️  Failed to load checkpoint: {e}")
        return None


# ==============================================================================
# UTILITY FUNCTIONS
# ==============================================================================

def format_duration(seconds: float) -> str:
    """Format duration in seconds as human-readable string."""
    if seconds < 60:
        return f"{seconds:.1f}s"
    elif seconds < 3600:
        minutes = seconds / 60
        return f"{minutes:.1f}m"
    else:
        hours = seconds / 3600
        return f"{hours:.1f}h"


def estimate_remaining_time(
    completed: int,
    total: int,
    elapsed_seconds: float
) -> str:
    """
    Estimate remaining time based on progress.

    Args:
        completed: Number of items completed
        total: Total number of items
        elapsed_seconds: Time elapsed so far

    Returns:
        Human-readable time estimate
    """
    if completed == 0:
        return "unknown"

    avg_time_per_item = elapsed_seconds / completed
    remaining_items = total - completed
    remaining_seconds = avg_time_per_item * remaining_items

    return format_duration(remaining_seconds)


# ==============================================================================
# MAIN (for testing)
# ==============================================================================

if __name__ == "__main__":
    print("utils.py - GitHub Metrics Collection Helper Functions")
    print("=" * 60)
    print("\nTesting rate limit check...")
    check_rate_limit()

    print("\nTesting API request...")
    response = make_api_request(f"{GITHUB_API_BASE}/repos/pygame/pygame")
    if response:
        data = response.json()
        print(f"✅ Successfully fetched repo info for pygame/pygame")
        print(f"   Stars: {data.get('stargazers_count', 'N/A')}")
        print(f"   Forks: {data.get('forks_count', 'N/A')}")

    print("\n" + "=" * 60)
    print("All tests complete!")
