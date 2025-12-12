import requests
import pandas as pd

# Add project root to path for imports
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../..')))
import time
import os

# Configuration
SONAR_HOST = "http://localhost:9000"
SONAR_TOKEN = "sqa_e4ff3f34e9fc33ab4ae64ee75c745ec4e132aebe"  # Same token from Step 6
OUTPUT_DIR = "outputs"  # Save to outputs directory

# Create output directory if it doesn't exist
os.makedirs(OUTPUT_DIR, exist_ok=True)

# Read the versions
versions = []
with open('sonar_versions.txt', 'r') as f:
    for line in f:
        line = line.strip()
        if not line:  # Skip empty lines
            continue
        parts = line.split(',')
        repo = parts[0]
        version = parts[1]
        date = parts[2]
        # parts[3] is commit_hash, which we don't need here

        versions.append({
            'repo': repo,
            'version': version,
            'date': date
        })

# API authentication
auth = (SONAR_TOKEN, '')

# Function to get project metrics
def get_metrics(project_key):
    """Get SQALE metrics from SonarQube API"""
    
    # Metrics to fetch
    metrics = [
        'sqale_rating',           # Maintainability Rating (A-E)
        'sqale_index',            # Technical Debt (minutes)
        'sqale_debt_ratio',       # Debt Ratio (%)
        'code_smells',            # Number of Code Smells
        'ncloc',                  # Lines of Code
    ]
    
    url = f"{SONAR_HOST}/api/measures/component"
    params = {
        'component': project_key,
        'metricKeys': ','.join(metrics)
    }
    
    try:
        response = requests.get(url, params=params, auth=auth)
        response.raise_for_status()
        data = response.json()
        
        # Parse metrics
        measures = {}
        for measure in data['component']['measures']:
            metric = measure['metric']
            value = measure.get('value', '')
            measures[metric] = value
        
        # Convert technical debt from minutes to days
        try:
            sqale_minutes = float(measures.get('sqale_index', 0) or 0)
            sqale_days = sqale_minutes / (60 * 8)  # 8-hour workday
        except (ValueError, TypeError):
            sqale_days = 0
        
        # Convert rating number to letter
        rating_map = {'1.0': 'A', '1': 'A', '2.0': 'B', '2': 'B', '3.0': 'C', '3': 'C', '4.0': 'D', '4': 'D', '5.0': 'E', '5': 'E'}
        sqale_rating = rating_map.get(str(measures.get('sqale_rating', '')), 'N/A')
        
        return {
            'sqale_rating': sqale_rating,
            'technical_debt_days': round(sqale_days, 2),
            'debt_ratio': measures.get('sqale_debt_ratio', ''),
            'code_smells': measures.get('code_smells', ''),
            'ncloc': measures.get('ncloc', ''),
            'status': 'SUCCESS'
        }
        
    except Exception as e:
        print(f"ERROR getting metrics for {project_key}: {e}")
        return {
            'sqale_rating': 'ERROR',
            'technical_debt_days': '',
            'debt_ratio': '',
            'code_smells': '',
            'ncloc': '',
            'status': 'ERROR'
        }

# Extract metrics for all versions
results = []

print("Extracting SQALE metrics from SonarQube...")
print("=" * 60)

for v in versions:
    repo = v['repo']
    version = v['version']
    date = v['date']
    
    # Generate project key (same as in scanning script)
    repo_name = repo.replace('/', '_')
    project_key = f"{repo_name}_{version}".replace('.', '_').replace('-', '_')
    
    print(f"\nFetching: {repo} {version}")
    print(f"Project key: {project_key}")
    
    metrics = get_metrics(project_key)
    
    result = {
        'engine': repo,
        'version': version,
        'release_date': date,
        **metrics
    }
    
    results.append(result)
    
    print(f"  Rating: {metrics['sqale_rating']}")
    print(f"  Tech Debt: {metrics['technical_debt_days']} days")
    print(f"  Debt Ratio: {metrics['debt_ratio']}%")
    print(f"  Code Smells: {metrics['code_smells']}")
    
    time.sleep(0.5)  # Be nice to API

# Save to CSV
df = pd.DataFrame(results)
output_file = os.path.join(OUTPUT_DIR, 'sqale_maintainability_metrics.csv')
df.to_csv(output_file, index=False)

print("\n" + "=" * 60)
print("✅ SQALE metrics extracted!")
print(f"📁 Saved to: {output_file}")
print("=" * 60)
print("\nSummary:")
print(df[['engine', 'version', 'sqale_rating', 'technical_debt_days', 'debt_ratio']].to_string())

# Print success/error counts
success_count = len(df[df['status'] == 'SUCCESS'])
error_count = len(df[df['status'] == 'ERROR'])
print(f"\n✅ Successful: {success_count}/{len(df)}")
if error_count > 0:
    print(f"❌ Errors: {error_count}")
    print("\nProjects with errors:")
    error_df = df[df['status'] == 'ERROR']
    for _, row in error_df.iterrows():
        print(f"  - {row['engine']} {row['version']}")
