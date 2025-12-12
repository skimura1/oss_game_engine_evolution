#!/bin/bash

# Configuration
SONAR_HOST="http://localhost:9000"
SONAR_TOKEN="sqa_e4ff3f34e9fc33ab4ae64ee75c745ec4e132aebe"
REPOS_DIR="$HOME/oss_research/repos"
OUTPUT_DIR="$HOME/oss_research/outputs"
OUTPUT_CSV="$OUTPUT_DIR/sonar_rq2_scan_log.csv"

# Create output directory
mkdir -p "$OUTPUT_DIR"

# Create CSV header
echo "engine,sqale_rating,technical_debt_days,debt_ratio,code_smells,scan_status" > "$OUTPUT_CSV"

# RQ2 Engines (current versions)
# Format: "repo_dir|github_repo"
engines=(
    "godotengine_godot|godotengine/godot"
    "bevyengine_bevy|bevyengine/bevy"
    "libgdx_libgdx|libgdx/libgdx"
)

for engine_pair in "${engines[@]}"; do
    # Split by |
    repo_dir="${engine_pair%%|*}"
    repo="${engine_pair##*|}"
    repo_path="$REPOS_DIR/$repo_dir"

    echo "========================================"
    echo "Scanning: $repo (current version)"
    echo "========================================"
    echo "Repo dir: $repo_dir"
    echo "Repo path: $repo_path"

    # Check if repo exists
    if [ ! -d "$repo_path" ]; then
        echo "ERROR: Repository not found at $repo_path"

        # If not cloned, clone it now
        echo "Cloning $repo..."
        mkdir -p "$REPOS_DIR"
        git clone "https://github.com/${repo}.git" "$repo_path"

        if [ ! -d "$repo_path" ]; then
            echo "ERROR: Failed to clone $repo"
            echo "$repo,ERROR,,,," >> "$OUTPUT_CSV"
            continue
        fi
    fi

    # Go to repo
    cd "$repo_path" || {
        echo "ERROR: Cannot cd to $repo_path"
        echo "$repo,ERROR,,,," >> "$OUTPUT_CSV"
        continue
    }

    # Update to latest
    echo "Updating to latest version..."
    git fetch --all
    git reset --hard HEAD
    git clean -fd
    git checkout main 2>/dev/null || git checkout master 2>/dev/null || git checkout develop 2>/dev/null
    git pull

    # Create project key
    project_key="${repo_dir}_current"

    echo "Project key: $project_key"

    # Run SonarScanner
    echo "Starting scan..."
    sonar-scanner \
      -Dsonar.projectKey="$project_key" \
      -Dsonar.sources=. \
      -Dsonar.host.url="$SONAR_HOST" \
      -Dsonar.token="$SONAR_TOKEN" \
      -Dsonar.scm.disabled=true \
      -Dsonar.java.binaries=. \
      -Dsonar.exclusions="**/test/**,**/tests/**,**/docs/**,**/doc/**,**/*.md,**/*.java,**/build/**,**/bin/**,**/obj/**,**/target/**,**/examples/**" \
      -Dsonar.coverage.exclusions="**/*"

    if [ $? -eq 0 ]; then
        echo "SUCCESS: Scan completed for $repo"
        echo "$repo,PENDING,,,," >> "$OUTPUT_CSV"
    else
        echo "ERROR: Scan failed for $repo"
        echo "$repo,ERROR,,,," >> "$OUTPUT_CSV"
    fi

    echo ""
    sleep 10

done

echo "========================================"
echo "All RQ2 scans submitted!"
echo "========================================"
echo ""
echo "Wait 10-20 minutes for SonarQube to analyze."
echo "Then run: python3 extract_sqale_rq2.py"
echo ""
echo "Results will be saved to: $OUTPUT_DIR/sqale_rq2_maintainability_metrics.csv"
