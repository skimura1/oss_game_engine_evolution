"""
extract_sqale_rq2.py
Extract SonarQube SQALE maintainability metrics for RQ2 (cross-sectional analysis).

This script extracts maintainability metrics for the current versions of:
- godotengine/godot
- bevyengine/bevy
- libgdx/libgdx

Prerequisites:
- SonarQube server running on localhost:9000
- Repositories already scanned with scan_rq2.sh

Output: outputs/sqale_rq2_maintainability_metrics.csv
"""

import requests
import pandas as pd

# Add project root to path for imports
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../..')))
import time
import os
from datetime import datetime

# Configuration
SONAR_HOST = "http://localhost:9000"
SONAR_TOKEN = "sqa_e4ff3f34e9fc33ab4ae64ee75c745ec4e132aebe"
OUTPUT_DIR = "outputs"

# Create output directory if it doesn't exist
os.makedirs(OUTPUT_DIR, exist_ok=True)

# RQ2 Engines (current versions)
engines = {
    'godotengine_godot_current': 'godotengine/godot',
    'bevyengine_bevy_current': 'bevyengine/bevy',
    'libgdx_libgdx_current': 'libgdx/libgdx',
}

# API authentication
auth = (SONAR_TOKEN, '')


def get_metrics(project_key):
    """Get SQALE metrics from SonarQube API"""

    # Metrics to fetch
    metrics = [
        'sqale_rating',           # Maintainability Rating (A-E)
        'sqale_index',            # Technical Debt (minutes)
        'sqale_debt_ratio',       # Debt Ratio (%)
        'code_smells',            # Number of Code Smells
        'ncloc',                  # Lines of Code
        'complexity',             # Cyclomatic Complexity
        'cognitive_complexity',   # Cognitive Complexity
        'duplicated_lines_density',  # Duplication %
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
        rating_map = {
            '1.0': 'A', '1': 'A',
            '2.0': 'B', '2': 'B',
            '3.0': 'C', '3': 'C',
            '4.0': 'D', '4': 'D',
            '5.0': 'E', '5': 'E'
        }
        sqale_rating = rating_map.get(str(measures.get('sqale_rating', '')), 'N/A')

        return {
            'sqale_rating': sqale_rating,
            'technical_debt_days': round(sqale_days, 2),
            'debt_ratio': measures.get('sqale_debt_ratio', ''),
            'code_smells': measures.get('code_smells', ''),
            'ncloc': measures.get('ncloc', ''),
            'complexity': measures.get('complexity', ''),
            'cognitive_complexity': measures.get('cognitive_complexity', ''),
            'duplicated_lines_density': measures.get('duplicated_lines_density', ''),
            'status': 'SUCCESS'
        }

    except Exception as e:
        print(f"  ERROR getting metrics for {project_key}: {e}")
        return {
            'sqale_rating': 'ERROR',
            'technical_debt_days': '',
            'debt_ratio': '',
            'code_smells': '',
            'ncloc': '',
            'complexity': '',
            'cognitive_complexity': '',
            'duplicated_lines_density': '',
            'status': 'ERROR'
        }


# Extract metrics for all engines
results = []
collection_timestamp = datetime.now().isoformat()

print("=" * 70)
print("Extracting SQALE metrics for RQ2 from SonarQube...")
print("=" * 70)
print(f"Collection timestamp: {collection_timestamp}")
print()

for project_key, engine in engines.items():
    print(f"Fetching: {engine}")
    print(f"  Project key: {project_key}")

    metrics = get_metrics(project_key)

    result = {
        'engine': engine,
        'collection_date': collection_timestamp,
        **metrics
    }

    results.append(result)

    if metrics['status'] == 'SUCCESS':
        print(f"  ✅ Rating: {metrics['sqale_rating']}")
        print(f"     Tech Debt: {metrics['technical_debt_days']} days")
        print(f"     Debt Ratio: {metrics['debt_ratio']}%")
        print(f"     Code Smells: {metrics['code_smells']}")
        print(f"     Lines of Code: {metrics['ncloc']}")
    else:
        print(f"  ❌ Failed to fetch metrics")

    print()
    time.sleep(0.5)  # Be nice to API

# Save to CSV
df = pd.DataFrame(results)

# Ensure columns are in the correct order
columns = [
    'engine',
    'collection_date',
    'sqale_rating',
    'technical_debt_days',
    'debt_ratio',
    'code_smells',
    'ncloc',
    'complexity',
    'cognitive_complexity',
    'duplicated_lines_density',
    'status'
]
df = df[columns]

output_file = os.path.join(OUTPUT_DIR, 'sqale_rq2_maintainability_metrics.csv')
df.to_csv(output_file, index=False)

print("=" * 70)
print("✅ SQALE RQ2 metrics extracted!")
print("=" * 70)
print(f"📁 Saved to: {output_file}")
print(f"📅 Collection date: {collection_timestamp}")
print()
print("Summary:")
print(df[['engine', 'sqale_rating', 'technical_debt_days', 'debt_ratio', 'code_smells']].to_string(index=False))

# Print success/error counts
success_count = len(df[df['status'] == 'SUCCESS'])
error_count = len(df[df['status'] == 'ERROR'])
print()
print(f"✅ Successful: {success_count}/{len(df)}")

if error_count > 0:
    print(f"❌ Errors: {error_count}")
    print()
    print("Engines with errors:")
    error_df = df[df['status'] == 'ERROR']
    for _, row in error_df.iterrows():
        print(f"  - {row['engine']}")
    print()
    print("Troubleshooting:")
    print("  1. Check SonarQube server is running: http://localhost:9000")
    print("  2. Verify projects were scanned successfully")
    print("  3. Check project keys in SonarQube UI")
else:
    print()
    print("🎉 All engines extracted successfully!")
