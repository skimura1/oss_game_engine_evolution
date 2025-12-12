# OSS Game Engine Maintainability Analysis

A research project analyzing the relationship between community engagement and code maintainability in open-source game engines using GitHub metrics, SonarQube/SQALE, and SIG complexity analysis.

## Overview

This project collects and analyzes metrics from popular open-source game engines to understand:
- **RQ1 (Temporal Analysis)**: How code quality evolves over time across major versions
- **RQ2 (Cross-Sectional Analysis)**: How different engines compare in their current state

### Engines Analyzed

**RQ1 - Temporal Evolution:**
- [Godot Engine](https://github.com/godotengine/godot) (C++) - v1.0, v3.0, v4.0
- [PyGame](https://github.com/pygame/pygame) (Python/C) - v1.9.5, v2.0.0, v2.6.0
- [Cocos2d-x](https://github.com/cocos2d/cocos2d-x) (C++) - v3.0, v3.17, v4.0

**RQ2 - Current State Comparison:**
- [Godot Engine](https://github.com/godotengine/godot) (C++)
- [Bevy](https://github.com/bevyengine/bevy) (Rust)
- [libGDX](https://github.com/libgdx/libgdx) (Java)

## Features

- **GitHub Metrics Collection**: Stars, contributors, commits, issues, pull requests
- **SQALE Maintainability**: Technical debt, code smells, maintainability ratings via SonarQube
- **SIG Complexity Analysis**: Cyclomatic complexity risk categories and quality stars
- **Automated Data Pipeline**: Handles rate limiting, checkpointing, and error recovery
- **Master Dataset Creation**: Combines all metrics into unified datasets ready for analysis

## Quick Start

### 1. Prerequisites

- Python 3.13+
- GitHub Personal Access Token ([create one here](https://github.com/settings/tokens))
- SonarQube (optional, for SQALE metrics)

### 2. Installation

```bash
# Clone the repository
git clone https://github.com/yourusername/oss-research.git
cd oss-research

# Install dependencies
pip install -r requirements.txt
# OR using uv
uv sync
```

### 3. Configuration

```bash
# Copy the example config
cp config.example.py config.py

# Edit config.py and add your GitHub token
# GITHUB_TOKEN = "your_token_here"
```

### 4. Verify Setup

```bash
python verify_setup.py
```

### 5. Clone Repositories

```bash
mkdir -p repos

# RQ1 engines
git clone https://github.com/godotengine/godot.git repos/godotengine_godot
git clone https://github.com/pygame/pygame.git repos/pygame_pygame
git clone https://github.com/cocos2d/cocos2d-x.git repos/cocos2d_cocos2d-x

# RQ2 engines
git clone https://github.com/bevyengine/bevy.git repos/bevyengine_bevy
git clone https://github.com/libgdx/libgdx.git repos/libgdx_libgdx
```

### 6. Collect Data

```bash
# Collect all metrics (recommended)
python scripts/run_collection.py --both

# Or collect individually:
python collect_rq1.py  # Temporal analysis
python collect_rq2.py  # Cross-sectional analysis
```

### 7. Create Master Datasets

```bash
python create_master_dataset.py
```

This creates three files in `outputs/`:
- `master_rq1_temporal.csv` - Temporal metrics across versions
- `master_rq2_cross_sectional.csv` - Current state comparison
- `master_combined_all.csv` - Combined dataset for comprehensive analysis

## Project Structure

```
oss-research/
├── README.md                   # This file
├── LICENSE                     # MIT License
├── CONTRIBUTING.md             # Contribution guidelines
├── pyproject.toml             # Project dependencies
├── requirements.txt           # Pip requirements
├── config.example.py          # Configuration template
├── config.py                  # Your config (not committed)
│
├── collect_rq1.py             # Convenience wrapper for RQ1 collection
├── collect_rq2.py             # Convenience wrapper for RQ2 collection
├── create_master_dataset.py   # Convenience wrapper for dataset creation
├── verify_setup.py            # Convenience wrapper for setup verification
│
├── scripts/                   # All analysis scripts
│   ├── collection/            # Data collection scripts
│   │   ├── collect_rq1_metrics.py     # RQ1 temporal metrics
│   │   ├── collect_rq2_metrics.py     # RQ2 cross-sectional metrics
│   │   ├── sig_rq1_temporal.py        # SIG complexity (RQ1)
│   │   ├── sig_rq2_cross_sectional.py # SIG complexity (RQ2)
│   │   ├── extract_sqale_metric.py    # SQALE metrics (RQ1)
│   │   └── extract_sqale_rq2.py       # SQALE metrics (RQ2)
│   │
│   ├── analysis/              # Analysis and processing scripts
│   │   ├── create_master_dataset.py   # Combine all metrics
│   │   ├── combine_rq2_data.py        # RQ2 data combination
│   │   ├── sig_complexity_rating.py   # SIG rating calculation
│   │   └── oss_maintainability_analysis.py  # Main analysis
│   │
│   ├── utils.py               # Shared utilities
│   ├── verify_setup.py        # Setup verification
│   ├── verify_tags.py         # Verify git tags exist
│   ├── run_collection.py      # Orchestrator script
│   └── scan_*.sh              # Shell scripts for scanning
│
├── docs/                      # Documentation
│   ├── QUICKSTART.md
│   ├── COLLECTION_README.md
│   ├── MASTER_DATASET_GUIDE.md
│   ├── SIG_RQ1_GUIDE.md
│   └── SONARQUBE_RQ2_GUIDE.md
│
├── .github/                   # GitHub templates
│   ├── ISSUE_TEMPLATE/
│   └── pull_request_template.md
│
├── repos/                     # Cloned repositories (gitignored)
├── outputs/                   # Generated datasets (gitignored)
└── analysis_results/          # Analysis outputs (gitignored)
```

## Data Collection Details

### GitHub Metrics
- **Stars**: Total stargazers (measure of popularity)
- **Contributors**: Unique contributors count
- **Commits**: Total commit count
- **Issues**: Created, open, closed counts
- **Pull Requests**: Merged, open, total counts

### SQALE/SonarQube Maintainability
- **Technical Debt**: Estimated days to fix all issues
- **Debt Ratio**: Technical debt as % of development time
- **Code Smells**: Maintainability issue count
- **SQALE Rating**: A-E maintainability grade

### SIG Complexity Analysis
- **Cyclomatic Complexity**: McCabe complexity per function
- **Risk Categories**: % of code in Low/Moderate/High/Very High risk
- **SIG Stars**: 1-5 quality rating based on ISO 25010
- **LOC Breakdown**: Lines of code per risk category

## Usage Examples

### Analyze Temporal Trends

```python
import pandas as pd
import matplotlib.pyplot as plt

# Load RQ1 data
df = pd.read_csv('outputs/master_rq1_temporal.csv')

# Plot Godot's evolution
godot = df[df['engine'] == 'godotengine/godot']
plt.plot(godot['version'], godot['sig_stars'], marker='o')
plt.title('Godot Engine: Quality Over Time')
plt.ylabel('SIG Stars')
plt.show()
```

### Compare Engines

```python
import pandas as pd

# Load RQ2 data
df = pd.read_csv('outputs/master_rq2_cross_sectional.csv')

# Compare technical debt
print(df[['engine', 'technical_debt_days', 'sig_stars']])
```

See [`docs/MASTER_DATASET_GUIDE.md`](docs/MASTER_DATASET_GUIDE.md) for more examples.

## Documentation

- **[QUICKSTART.md](docs/QUICKSTART.md)** - Quick start guide for data collection
- **[COLLECTION_README.md](docs/COLLECTION_README.md)** - Detailed collection process documentation
- **[MASTER_DATASET_GUIDE.md](docs/MASTER_DATASET_GUIDE.md)** - Master dataset usage and examples
- **[SIG_RQ1_GUIDE.md](docs/SIG_RQ1_GUIDE.md)** - SIG complexity analysis for RQ1
- **[SONARQUBE_RQ2_GUIDE.md](docs/SONARQUBE_RQ2_GUIDE.md)** - SonarQube analysis for RQ2

## Research Applications

This dataset can be used to investigate:
- Does community growth correlate with code quality improvements?
- How does complexity evolve as projects mature?
- Do popular engines have better maintainability?
- Language choice impact on code quality (C++ vs Rust vs Java)
- Technical debt accumulation patterns over time

## Limitations

- GitHub API rate limits (5,000 requests/hour with token)
- SonarQube analysis requires local scanner setup
- Repository size impacts analysis time
- Historical metrics limited to available git tags

## Contributing

Contributions are welcome! Please feel free to submit a Pull Request.

## License

MIT License - See LICENSE file for details

## Citation

If you use this dataset in your research, please cite:

```bibtex
@software{oss_game_engine_analysis,
  author = {Your Name},
  title = {OSS Game Engine Maintainability Analysis},
  year = {2024},
  url = {https://github.com/yourusername/oss-research}
}
```

## Acknowledgments

- Game engine communities for open-sourcing their work
- GitHub API for metric access
- SonarQube for static analysis capabilities
- Software Improvement Group (SIG) for complexity metrics methodology
