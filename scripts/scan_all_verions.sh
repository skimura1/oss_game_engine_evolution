#!/bin/bash

# Configuration
SONAR_HOST="http://localhost:9000"
SONAR_TOKEN="sqa_e4ff3f34e9fc33ab4ae64ee75c745ec4e132aebe"  # Generate this in Step 6
REPOS_DIR="$HOME/oss_research/repos"
VERSIONS_FILE="sonar_versions.txt"
OUTPUT_CSV="sqale_results.csv"

# Create CSV header
echo "engine,version,date,sqale_rating,technical_debt_days,debt_ratio,code_smells,scan_status" > $OUTPUT_CSV

# Read versions file (now with commit hashes)
while IFS=',' read -r repo version date commit_hash; do
    echo "========================================"
    echo "Scanning: $repo $version ($date)"
    echo "Commit: $commit_hash"
    echo "========================================"
    
    # Get repo directory name
    repo_name=$(echo $repo | tr '/' '_')
    repo_path="$REPOS_DIR/$repo_name"
    
    # Check if repo exists
    if [ ! -d "$repo_path" ]; then
        echo "ERROR: Repository not found at $repo_path"
        echo "$repo,$version,$date,ERROR,,,," >> $OUTPUT_CSV
        continue
    fi
    
    # Go to repo
    cd "$repo_path"
    
    # Checkout the specific commit (force clean)
    echo "Checking out commit $commit_hash..."
    git fetch --all
    git reset --hard HEAD  # Discard any local changes
    git clean -fd          # Remove untracked files
    git checkout $commit_hash
    
    if [ $? -ne 0 ]; then
        echo "ERROR: Failed to checkout $commit_hash"
        echo "$repo,$version,$date,ERROR,,,," >> $OUTPUT_CSV
        continue
    fi
    
    # Create unique project key
    project_key="${repo_name}_${version}"
    project_key=$(echo $project_key | tr '.' '_' | tr '-' '_')
    
    echo "Project key: $project_key"
    
    # Run SonarScanner
    echo "Starting scan..."
    sonar-scanner \
      -Dsonar.projectKey=$project_key \
      -Dsonar.sources=. \
      -Dsonar.host.url=$SONAR_HOST \
      -Dsonar.token=$SONAR_TOKEN \
      -Dsonar.scm.disabled=true \
      -Dsonar.java.binaries=. \
      -Dsonar.exclusions="**/test/**,**/tests/**,**/docs/**,**/doc/**,**/*.md,**/*.java" \
      -Dsonar.coverage.exclusions="**/*"
    
    if [ $? -eq 0 ]; then
        echo "SUCCESS: Scan completed for $repo $version"
        echo "$repo,$version,$date,PENDING,,,," >> $OUTPUT_CSV
    else
        echo "ERROR: Scan failed for $repo $version"
        echo "$repo,$version,$date,ERROR,,,," >> $OUTPUT_CSV
    fi
    
    echo ""
    sleep 10
    
done < "$VERSIONS_FILE"

echo "========================================"
echo "All scans submitted!"
echo "========================================"
