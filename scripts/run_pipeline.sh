#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"

source "$PROJECT_DIR/.venv/bin/activate"

echo "=== DataFlow Pro: End-to-End Pipeline ==="

# Step 1: Download data
echo ""
echo "[1/5] Downloading dataset..."
python "$PROJECT_DIR/scripts/download_dataset.py"

# Step 2: Run PySpark ingestion
echo ""
echo "[2/5] Running data ingestion..."
python "$PROJECT_DIR/ingestion/notebooks/01_ingest_csv.py"
python "$PROJECT_DIR/ingestion/notebooks/02_ingest_json.py"

# Step 3: Data quality checks
echo ""
echo "[3/5] Running data quality checks..."
python "$PROJECT_DIR/ingestion/notebooks/03_data_quality.py"

# Step 4: dbt build
echo ""
echo "[4/5] Running dbt build..."
cd "$PROJECT_DIR/dbt_project"
dbt deps
dbt build

# Step 5: Generate docs
echo ""
echo "[5/5] Generating dbt docs..."
dbt docs generate

echo ""
echo "=== Pipeline Complete ==="
echo "View dbt docs: cd dbt_project && dbt docs serve"
echo "Run dashboard: make dashboard"
